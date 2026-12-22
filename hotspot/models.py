"""Database tables for the hostel hotspot system (report Chapter 7, Tables 7.4 to 7.9)."""
from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

phone_validator = RegexValidator(
    r"^254(7|1)\d{8}$", "Use the format 2547XXXXXXXX or 2541XXXXXXXX."
)


class Site(models.Model):
    """One hostel. Lets the same system serve several hostels (NFR11)."""

    name = models.CharField(max_length=100, unique=True)
    location = models.CharField(max_length=100, blank=True)
    router_address = models.GenericIPAddressField(protocol="IPv4")

    class Meta:
        db_table = "site"

    def __str__(self):
        return self.name


class Operator(models.Model):
    """A person who manages a site. Login and hashed password are in Django's User."""

    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        CARETAKER = "caretaker", "Caretaker"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    site = models.ForeignKey(Site, on_delete=models.PROTECT, related_name="operators")
    role = models.CharField(max_length=10, choices=Role, default=Role.OWNER)

    class Meta:
        db_table = "operator"

    def __str__(self):
        return f"{self.user} ({self.site})"


class Customer(models.Model):
    """The person who paid. The phone number is the identity, never the MAC address."""

    phone_number = models.CharField(max_length=12, unique=True, validators=[phone_validator])
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "customer"

    def __str__(self):
        return self.phone_number


class Package(models.Model):
    """Something a student can buy, e.g. "1 day" for KES 30."""

    site = models.ForeignKey(Site, on_delete=models.PROTECT, related_name="packages")
    name = models.CharField(max_length=50)
    duration_minutes = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    price_kes = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    rate_limit = models.CharField(max_length=20, default="2M/2M", help_text="Upload/download")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "package"
        constraints = [
            models.CheckConstraint(
                condition=Q(duration_minutes__gt=0), name="package_duration_above_zero"
            ),
            models.CheckConstraint(condition=Q(price_kes__gt=0), name="package_price_above_zero"),
        ]

    def __str__(self):
        return f"{self.name} - KES {self.price_kes}"


class Payment(models.Model):
    """One attempt to pay, whether it succeeds or not."""

    class Method(models.TextChoices):
        DARAJA = "daraja", "M-Pesa (Daraja)"
        SIMULATOR = "simulator", "Simulator"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
        TIMEOUT = "timeout", "Timed out"

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="payments")
    package = models.ForeignKey(Package, on_delete=models.PROTECT, related_name="payments")
    checkout_request_id = models.CharField(max_length=64, unique=True)
    mpesa_receipt = models.CharField(max_length=20, unique=True, null=True, blank=True)
    amount_kes = models.PositiveIntegerField()
    method = models.CharField(max_length=10, choices=Method)
    status = models.CharField(max_length=10, choices=Status, default=Status.PENDING)
    created_at = models.DateTimeField(default=timezone.now)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "payment"

    def __str__(self):
        return f"{self.customer} KES {self.amount_kes} ({self.status})"


class Subscription(models.Model):
    """A package that has been paid for. It belongs to the customer, not to a device."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        EXPIRED = "expired", "Expired"

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="subscriptions")
    package = models.ForeignKey(Package, on_delete=models.PROTECT, related_name="subscriptions")
    payment = models.OneToOneField(Payment, on_delete=models.PROTECT)
    site = models.ForeignKey(Site, on_delete=models.PROTECT, related_name="subscriptions")
    pin_hash = models.CharField(max_length=128)
    starts_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status, default=Status.ACTIVE)

    class Meta:
        db_table = "subscription"
        constraints = [
            models.CheckConstraint(
                condition=Q(expires_at__gt=F("starts_at")), name="subscription_expires_after_start"
            ),
        ]

    def __str__(self):
        return f"{self.customer} - {self.package.name} ({self.status})"


class DeviceSession(models.Model):
    """One device using a subscription. A new device gets a new row; the old row is closed."""

    class EndReason(models.TextChoices):
        MOVED = "moved_to_new_device", "Moved to new device"
        EXPIRED = "expired", "Expired"
        LOGGED_OUT = "logged_out", "Logged out"

    subscription = models.ForeignKey(
        Subscription, on_delete=models.PROTECT, related_name="device_sessions"
    )
    mac_address = models.CharField(max_length=17)
    ip_address = models.GenericIPAddressField(protocol="IPv4")
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    end_reason = models.CharField(max_length=20, choices=EndReason, null=True, blank=True)

    class Meta:
        db_table = "device_session"
        constraints = [
            # Partial unique index: only one OPEN session per subscription (FR8).
            models.UniqueConstraint(
                fields=["subscription"],
                condition=Q(ended_at__isnull=True),
                name="one_open_session_per_subscription",
            ),
        ]

    def __str__(self):
        return f"{self.mac_address} ({'open' if self.ended_at is None else 'closed'})"


class RecoveryAttempt(models.Model):
    """Every try at restoring access. Used for the 5-attempts lockout (FR10)."""

    class Method(models.TextChoices):
        PIN = "pin", "Phone + PIN"
        RECEIPT = "receipt", "M-Pesa receipt"

    phone_number = models.CharField(max_length=12)
    subscription = models.ForeignKey(
        Subscription, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="recovery_attempts",
    )
    mac_address = models.CharField(max_length=17)
    method = models.CharField(max_length=10, choices=Method)
    success = models.BooleanField()
    attempted_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "recovery_attempt"
        indexes = [
            models.Index(fields=["phone_number", "attempted_at"], name="recovery_phone_time"),
        ]

    def __str__(self):
        return f"{self.phone_number} {'ok' if self.success else 'failed'}"
