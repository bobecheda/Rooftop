"""Tests that the database itself protects the project's core rules."""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Customer, DeviceSession, Package, Payment, Site, Subscription


class OneDevicePerPackageTests(TestCase):
    def setUp(self):
        site = Site.objects.create(name="Test hostel", router_address="192.168.88.1")
        package = Package.objects.create(
            site=site, name="1 day", duration_minutes=1440, price_kes=30
        )
        customer = Customer.objects.create(phone_number="254700000000")
        payment = Payment.objects.create(
            customer=customer, package=package, checkout_request_id="TEST-1",
            amount_kes=30, method=Payment.Method.SIMULATOR,
        )
        now = timezone.now()
        self.subscription = Subscription.objects.create(
            customer=customer, package=package, payment=payment, site=site,
            pin_hash="not-a-real-hash", starts_at=now, expires_at=now + timedelta(days=1),
        )
        self.phone = DeviceSession.objects.create(
            subscription=self.subscription, mac_address="AA:AA:AA:AA:AA:AA", ip_address="10.10.10.20"
        )

    def open_laptop_session(self):
        return DeviceSession.objects.create(
            subscription=self.subscription, mac_address="BB:BB:BB:BB:BB:BB", ip_address="10.10.10.21"
        )

    def test_second_open_device_is_refused(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.open_laptop_session()

    def test_new_device_allowed_after_old_one_is_closed(self):
        self.phone.ended_at = timezone.now()
        self.phone.end_reason = DeviceSession.EndReason.MOVED
        self.phone.save()
        self.open_laptop_session()
        self.assertEqual(self.subscription.device_sessions.count(), 2)


class PortalTests(TestCase):
    def setUp(self):
        site = Site.objects.create(name="Test hostel", router_address="192.168.88.1")
        self.package = Package.objects.create(
            site=site, name="1 day", duration_minutes=1440, price_kes=30
        )
        self.hidden = Package.objects.create(
            site=site, name="Old offer", duration_minutes=60, price_kes=5, is_active=False
        )

    def buy(self, phone="0712 345 678", package=None):
        return self.client.post(reverse("choose_package"), {
            "package": (package or self.package).pk, "phone_number": phone,
        })

    def test_only_active_packages_are_shown(self):
        response = self.client.get(reverse("choose_package"))
        self.assertContains(response, "1 day")
        self.assertContains(response, "KES 30")
        self.assertNotContains(response, "Old offer")

    def test_buying_creates_a_pending_payment(self):
        response = self.buy()
        payment = Payment.objects.get()
        self.assertRedirects(response, reverse("payment_status", args=[payment.checkout_request_id]))
        self.assertEqual(payment.status, Payment.Status.PENDING)
        self.assertEqual(payment.amount_kes, 30)
        self.assertEqual(payment.customer.phone_number, "254712345678")

    def test_same_number_written_differently_is_one_customer(self):
        for phone in ["0712345678", "+254 712 345 678", "254712345678", "712345678"]:
            self.buy(phone)
        self.assertEqual(Customer.objects.count(), 1)
        self.assertEqual(Payment.objects.count(), 4)

    def test_bad_phone_number_is_rejected(self):
        for phone in ["", "12345", "0812345678", "07123456789", "hello"]:
            self.assertEqual(self.buy(phone).status_code, 200)
        self.assertEqual(Payment.objects.count(), 0)

    def test_inactive_package_cannot_be_bought(self):
        self.buy(package=self.hidden)
        self.assertEqual(Payment.objects.count(), 0)

    def test_cancel_only_changes_a_pending_payment(self):
        self.buy()
        payment = Payment.objects.get()
        cancel = reverse("cancel_payment", args=[payment.checkout_request_id])
        self.client.post(cancel)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.CANCELLED)

        Payment.objects.update(status=Payment.Status.SUCCESS)
        self.client.post(cancel)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.SUCCESS)
