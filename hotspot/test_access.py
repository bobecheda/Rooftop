"""Tests for the full journey: join, pay, get online, come back, change device."""
from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from . import services
from .models import DeviceSession, Package, Payment, Site, Subscription
from .test_router import LAPTOP, PHONE, FakeRouter

PHONE_IP, LAPTOP_IP = "10.10.10.20", "10.10.10.21"


@override_settings(PAYMENT_SIMULATOR=True, HOTSPOT_NETWORK="10.10.10.0/24")
class OnlineTests(TestCase):
    def setUp(self):
        self.fake = FakeRouter()
        self.hosts = self.fake.path("ip", "hotspot", "host")
        self.hosts.add(**{"mac-address": PHONE, "address": PHONE_IP})
        self.hosts.add(**{"mac-address": LAPTOP, "address": LAPTOP_IP})
        self.connect = patch("hotspot.router.connect", return_value=self.fake).start()
        self.addCleanup(patch.stopall)

        site = Site.objects.create(name="Test hostel", router_address="192.168.88.1")
        self.package = Package.objects.create(
            site=site, name="1 day", duration_minutes=1440, price_kes=30
        )
        self.phone = Client(REMOTE_ADDR=PHONE_IP)

    def online(self):
        return [d["mac-address"] for d in self.fake.path("ip", "hotspot", "active")]

    def pay(self, client=None):
        client = client or self.phone
        client.post(reverse("choose_package"), {
            "package": self.package.pk, "phone_number": "0712345678",
        })
        args = [Payment.objects.latest("id").checkout_request_id]
        return client.post(
            reverse("simulate_payment", args=args), {"result": "success"}, follow=True
        )

    def go_online(self, client=None):
        args = [Payment.objects.latest("id").checkout_request_id]
        return (client or self.phone).post(reverse("go_online", args=args), follow=True)

    def pay_and_go_online(self):
        self.pay()
        return self.go_online()

    def test_pin_is_shown_before_the_device_goes_online(self):
        response = self.pay()
        self.assertContains(response, services.recovery_pin(Payment.objects.get()))
        self.assertContains(response, "I saved my PIN")
        self.assertEqual(self.online(), [])  # still offline, so the window stays open

        self.assertContains(self.go_online(), "You are online")
        self.assertEqual(self.online(), [PHONE])
        self.assertEqual(DeviceSession.objects.get().mac_address, PHONE)

    def test_same_device_coming_back_is_reconnected_without_paying(self):
        self.pay_and_go_online()
        self.fake.tables["ip/hotspot/active"].clear()  # Wi-Fi off, router forgets her
        response = Client(REMOTE_ADDR=PHONE_IP).get(reverse("choose_package"), follow=True)
        self.assertContains(response, "You are online")
        self.assertEqual(self.online(), [PHONE])
        self.assertEqual(DeviceSession.objects.count(), 1)

    def test_unknown_device_only_sees_the_packages(self):
        self.pay_and_go_online()
        response = Client(REMOTE_ADDR=LAPTOP_IP).get(reverse("choose_package"))
        self.assertContains(response, "Choose a package")
        self.assertEqual(self.online(), [PHONE])

    def test_opening_someone_elses_page_does_not_take_their_package(self):
        self.pay_and_go_online()
        url = reverse("payment_status", args=[Payment.objects.get().checkout_request_id])
        response = Client(REMOTE_ADDR=LAPTOP_IP).get(url)
        self.assertContains(response, "another device")
        self.assertEqual(self.online(), [PHONE])

    def test_payment_is_kept_when_the_router_is_down(self):
        self.pay()
        self.connect.side_effect = TimeoutError("timed out")
        with self.assertLogs("hotspot.views", "ERROR"):
            self.assertContains(self.go_online(), "Your payment is safe")
        self.assertEqual(Subscription.objects.count(), 1)
        self.assertEqual(DeviceSession.objects.count(), 0)

        self.connect.side_effect = None
        self.assertContains(self.go_online(), "You are online")

    def test_closing_the_window_before_going_online_does_not_lose_the_package(self):
        self.pay()
        response = self.phone.get(reverse("choose_package"), follow=True)
        self.assertContains(response, "I saved my PIN")

    def test_only_the_payer_can_press_go_online(self):
        self.pay()
        self.go_online(Client(REMOTE_ADDR=LAPTOP_IP))
        self.assertEqual(self.online(), [])

    def test_students_cannot_open_the_admin_site(self):
        self.assertEqual(self.phone.get("/admin/login/").status_code, 404)
        self.assertEqual(Client(REMOTE_ADDR="192.168.88.254").get("/admin/login/").status_code, 200)
