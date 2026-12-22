"""Everything the backend asks the MikroTik router to do, through the RouterOS API."""
import secrets
from contextlib import contextmanager

from django.conf import settings
from librouteros import connect
from librouteros.exceptions import LibRouterosError


class RouterError(Exception):
    """The router could not be reached, or it refused a command."""


@contextmanager
def router_api():
    """Open a connection to the router and always close it afterwards."""
    api = None
    try:
        api = connect(
            host=settings.ROUTER_HOST,
            username=settings.ROUTER_USER,
            password=settings.ROUTER_PASSWORD,
            port=8728,
            timeout=5,
        )
        yield api
    except (LibRouterosError, OSError) as err:
        raise RouterError(str(err)) from err
    finally:
        if api is not None:
            api.close()


def find_host_by_ip(api, ip):
    """Return the device using this hotspot IP address, or None."""
    for host in api.path("ip", "hotspot", "host"):
        if host.get("address") == ip:
            return host
    return None


def _ensure_profile(api, rate_limit):
    """Make sure a router profile exists for this speed limit, e.g. 2M/2M."""
    name = "speed-" + rate_limit.replace("/", "-")
    profiles = api.path("ip", "hotspot", "user", "profile")
    if not any(profile.get("name") == name for profile in profiles):
        # shared-users=1: the router also allows only one device per package (FR8).
        profiles.add(**{"name": name, "rate-limit": rate_limit, "shared-users": "1"})
    return name


def _remove_active(api, matches):
    """Disconnect every logged-in device for which matches(device) is true."""
    active = api.path("ip", "hotspot", "active")
    ids = [device[".id"] for device in active if matches(device)]
    if ids:
        active.remove(*ids)
    return len(ids)


def login_device(username, rate_limit, mac_address, ip_address):
    """Put a device online, after disconnecting any other device on the same package."""
    # A new random password for every login. Nobody types it, so it is never saved here.
    password = secrets.token_urlsafe(16)

    with router_api() as api:
        profile = _ensure_profile(api, rate_limit)

        users = api.path("ip", "hotspot", "user")
        existing = next((user for user in users if user.get("name") == username), None)
        if existing:
            users.update(**{".id": existing[".id"], "password": password, "profile": profile})
        else:
            users.add(name=username, password=password, profile=profile)

        _remove_active(api, lambda device: device.get("user") == username
                       or device.get("mac-address") == mac_address)

        # The router command: /ip hotspot active login user=... mac-address=... ip=...
        tuple(api.path("ip", "hotspot", "active")("login", **{
            "user": username,
            "password": password,
            "mac-address": mac_address,
            "ip": ip_address,
        }))


def logout_user(username):
    """Disconnect the device using this package. Returns how many were disconnected."""
    with router_api() as api:
        return _remove_active(api, lambda device: device.get("user") == username)


def remove_user(username):
    """End a package on the router: disconnect its device and delete its login."""
    with router_api() as api:
        _remove_active(api, lambda device: device.get("user") == username)
        users = api.path("ip", "hotspot", "user")
        ids = [user[".id"] for user in users if user.get("name") == username]
        if ids:
            users.remove(*ids)
