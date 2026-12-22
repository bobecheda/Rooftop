"""Connects packages (our database) with devices (the router)."""
import ipaddress

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import router
from .models import DeviceSession, Subscription


def hotspot_ip(request):
    """The visitor's hotspot IP address, or None if they are not on the hotspot.

    This is the address the connection really came from. It is never read from the web
    address or the form, because a student could change those to act as another device.
    """
    address = request.META.get("REMOTE_ADDR", "")
    try:
        inside = ipaddress.ip_address(address) in ipaddress.ip_network(settings.HOTSPOT_NETWORK)
    except ValueError:
        return None
    return address if inside else None


def mac_for_ip(ip):
    """Ask the router which MAC address is using this IP address."""
    with router.router_api() as api:
        host = router.find_host_by_ip(api, ip)
    if host is None:
        raise router.RouterError(f"No device with address {ip} is on the hotspot.")
    return host["mac-address"]


@transaction.atomic
def connect_device(subscription_id, ip):
    """Put this device online on this package, and close the previous device's session.

    If the router refuses, everything here is undone, so the database never says a device
    is online when it is not.
    """
    subscription = (
        Subscription.objects.select_for_update(of=("self",))
        .select_related("package")
        .get(pk=subscription_id)
    )
    now = timezone.now()
    if subscription.status != Subscription.Status.ACTIVE or subscription.expires_at <= now:
        raise ValueError("This package has ended.")

    mac = mac_for_ip(ip)
    current = subscription.device_sessions.filter(ended_at__isnull=True).first()
    if current and (current.mac_address != mac or current.ip_address != ip):
        current.ended_at = now
        current.end_reason = (
            DeviceSession.EndReason.MOVED if current.mac_address != mac
            else DeviceSession.EndReason.LOGGED_OUT
        )
        current.save(update_fields=["ended_at", "end_reason"])
        current = None
    if current is None:
        current = DeviceSession.objects.create(
            subscription=subscription, mac_address=mac, ip_address=ip, started_at=now
        )

    router.login_device(f"sub-{subscription.pk}", subscription.package.rate_limit, mac, ip)
    return current


def package_in_use(mac):
    """The active package this device was already using, for example before Wi-Fi went off."""
    session = (
        DeviceSession.objects.select_related("subscription__payment")
        .filter(
            mac_address=mac,
            ended_at__isnull=True,
            subscription__status=Subscription.Status.ACTIVE,
            subscription__expires_at__gt=timezone.now(),
        )
        .order_by("-started_at")
        .first()
    )
    return session.subscription if session else None
