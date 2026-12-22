"""Tests that the database itself protects the project's core rules."""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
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
