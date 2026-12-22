"""What happens when a payment is confirmed. Used by the simulator now and by Daraja later."""
import secrets
import string
from datetime import timedelta

from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import Payment, Subscription

PAYMENT_WAIT_SECONDS = 60


def recovery_pin(payment):
    """The 6-digit recovery PIN for a payment (FR4).

    It is calculated from the payment reference and the server's SECRET_KEY, so the page
    can show it again after a refresh without the PIN ever being saved in plain text.
    """
    digest = salted_hmac(
        "hotspot.recovery_pin", payment.checkout_request_id, algorithm="sha256"
    ).hexdigest()
    return f"{int(digest, 16) % 1_000_000:06d}"


def simulated_receipt():
    """A made-up receipt code that looks like an M-Pesa one."""
    characters = string.ascii_uppercase + string.digits
    return "SIM" + "".join(secrets.choice(characters) for _ in range(7))


@transaction.atomic
def confirm_payment(payment_id, receipt):
    """Mark a payment as paid and create its subscription, exactly once.

    The row is locked, so if the same confirmation arrives twice the second one waits,
    sees the payment is already successful, and returns the same subscription (NFR4).
    """
    payment = (
        Payment.objects.select_for_update(of=("self",))
        .select_related("package")
        .get(pk=payment_id)
    )
    if payment.status == Payment.Status.SUCCESS:
        return payment.subscription

    now = timezone.now()
    payment.status = Payment.Status.SUCCESS
    payment.mpesa_receipt = receipt
    payment.confirmed_at = now
    payment.save(update_fields=["status", "mpesa_receipt", "confirmed_at"])

    return Subscription.objects.create(
        customer_id=payment.customer_id,
        package=payment.package,
        payment=payment,
        site_id=payment.package.site_id,
        pin_hash=make_password(recovery_pin(payment)),
        starts_at=now,
        expires_at=now + timedelta(minutes=payment.package.duration_minutes),
    )


def close_pending_payment(payment_id, status):
    """Move a payment from pending to failed, cancelled or timeout. Paid ones never change."""
    return Payment.objects.filter(pk=payment_id, status=Payment.Status.PENDING).update(
        status=status
    )


def expire_if_too_old(payment):
    """Stop waiting after 60 seconds, so the student can try again (FR5)."""
    age = timezone.now() - payment.created_at
    if payment.status == Payment.Status.PENDING and age > timedelta(seconds=PAYMENT_WAIT_SECONDS):
        close_pending_payment(payment.pk, Payment.Status.TIMEOUT)
        payment.refresh_from_db(fields=["status"])
