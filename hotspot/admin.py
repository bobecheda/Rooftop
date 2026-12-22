"""Makes the tables visible in Django's admin site, for checking data during development."""
from django.contrib import admin

from .models import (
    Customer, DeviceSession, Operator, Package, Payment, RecoveryAttempt, Site, Subscription,
)


@admin.register(Site)
class SiteAdmin(admin.ModelAdmin):
    list_display = ("name", "location", "router_address")


@admin.register(Operator)
class OperatorAdmin(admin.ModelAdmin):
    list_display = ("user", "site", "role")


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("phone_number", "created_at")
    search_fields = ("phone_number",)


@admin.register(Package)
class PackageAdmin(admin.ModelAdmin):
    list_display = ("name", "site", "duration_minutes", "price_kes", "rate_limit", "is_active")
    list_filter = ("site", "is_active")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("customer", "package", "amount_kes", "method", "status", "mpesa_receipt")
    list_filter = ("status", "method")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("customer", "package", "starts_at", "expires_at", "status")
    list_filter = ("status",)
    readonly_fields = ("pin_hash",)


@admin.register(DeviceSession)
class DeviceSessionAdmin(admin.ModelAdmin):
    list_display = ("subscription", "mac_address", "ip_address", "started_at", "ended_at", "end_reason")


@admin.register(RecoveryAttempt)
class RecoveryAttemptAdmin(admin.ModelAdmin):
    list_display = ("phone_number", "method", "success", "attempted_at")
    list_filter = ("success", "method")
