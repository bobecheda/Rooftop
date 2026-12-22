"""Ends packages when their time is up (FR11, Figure 7.3)."""
import logging

from django.db import transaction
from django.utils import timezone

from . import router
from .models import DeviceSession, Subscription

logger = logging.getLogger(__name__)


@transaction.atomic
def expire_subscription(subscription_id):
    """End one package: router first, then the database.

    If the router cannot be reached, the package stays active here and is tried again a
    minute later. The database never says "expired" while the device is still online.
    """
    subscription = Subscription.objects.select_for_update().get(pk=subscription_id)
    if subscription.status != Subscription.Status.ACTIVE:
        return False

    if subscription.device_sessions.exists():
        router.remove_user(f"sub-{subscription.pk}")

    subscription.device_sessions.filter(ended_at__isnull=True).update(
        ended_at=timezone.now(), end_reason=DeviceSession.EndReason.EXPIRED
    )
    subscription.status = Subscription.Status.EXPIRED
    subscription.save(update_fields=["status"])
    return True


def expire_due_packages():
    """Find every active package whose time has passed and end it. Runs every minute."""
    due = Subscription.objects.filter(
        status=Subscription.Status.ACTIVE, expires_at__lte=timezone.now()
    ).order_by("expires_at").values_list("pk", flat=True)

    ended = 0
    for subscription_id in list(due):
        try:
            ended += expire_subscription(subscription_id)
        except router.RouterError as err:
            logger.error("Router problem, will try again in a minute: %s", err)
            break
    return f"{ended} package(s) ended"
