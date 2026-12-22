"""Tests for ending packages on time."""
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from . import router
from .expiry import expire_due_packages
from .models import Customer, DeviceSession, Package, Payment, Site, Subscription
from .test_router import LAPTOP, PHONE, FakeRouter


class ExpiryTests(TestCase):
    def setUp(self):
        self.fake = FakeRouter()
        self.connect = patch("hotspot.router.connect", return_value=self.fake).start()
        self.addCleanup(patch.stopall)
        self.site = Site.objects.create(name="Test hostel", router_address="192.168.88.1")
        self.package = Package.objects.create(
            site=self.site, name="1 hour", duration_minutes=60, price_kes=10
        )

    def online_package(self, phone, mac, minutes_left):
        customer = Customer.objects.create(phone_number=phone)
        payment = Payment.objects.create(
            customer=customer, package=self.package, checkout_request_id=phone,
            amount_kes=10, method="simulator", status="success",
        )
        expires = timezone.now() + timedelta(minutes=minutes_left)
        subscription = Subscription.objects.create(
            customer=customer, package=self.package, payment=payment, site=self.site,
            pin_hash="x", starts_at=expires - timedelta(hours=1), expires_at=expires,
        )
        DeviceSession.objects.create(
            subscription=subscription, mac_address=mac, ip_address="10.10.10.20"
        )
        router.login_device(f"sub-{subscription.pk}", "2M/2M", mac, "10.10.10.20")
        return subscription

    def online(self):
        return [d["mac-address"] for d in self.fake.path("ip", "hotspot", "active")]

    def test_only_the_finished_package_is_ended(self):
        finished = self.online_package("254700000001", PHONE, minutes_left=-1)
        running = self.online_package("254700000002", LAPTOP, minutes_left=30)
        self.assertEqual(expire_due_packages(), "1 package(s) ended")

        self.assertEqual(self.online(), [LAPTOP])
        finished.refresh_from_db()
        running.refresh_from_db()
        self.assertEqual(finished.status, "expired")
        self.assertEqual(running.status, "active")
        session = finished.device_sessions.get()
        self.assertEqual(session.end_reason, "expired")
        self.assertIsNotNone(session.ended_at)
        self.assertEqual(len(list(self.fake.path("ip", "hotspot", "user"))), 1)

    def test_router_down_keeps_it_active_and_tries_again(self):
        subscription = self.online_package("254700000001", PHONE, minutes_left=-1)
        self.connect.side_effect = TimeoutError("timed out")
        with self.assertLogs("hotspot.expiry", "ERROR"):
            self.assertEqual(expire_due_packages(), "0 package(s) ended")
        subscription.refresh_from_db()
        self.assertEqual(subscription.status, "active")

        self.connect.side_effect = None
        self.assertEqual(expire_due_packages(), "1 package(s) ended")
        self.assertEqual(self.online(), [])

    def test_running_twice_does_no_harm(self):
        self.online_package("254700000001", PHONE, minutes_left=-1)
        expire_due_packages()
        self.assertEqual(expire_due_packages(), "0 package(s) ended")
