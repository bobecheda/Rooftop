"""Tests for router.py using a small fake router, so they run without the real one."""
from unittest.mock import patch

from django.test import SimpleTestCase

from . import router

PHONE = "AA:AA:AA:AA:AA:AA"
LAPTOP = "BB:BB:BB:BB:BB:BB"


class FakePath:
    def __init__(self, api, name):
        self.api, self.name = api, name
        self.rows = api.tables.setdefault(name, [])

    def __iter__(self):
        return iter(list(self.rows))

    def add(self, **row):
        self.api.next_id += 1
        self.rows.append({**row, ".id": f"*{self.api.next_id}"})

    def update(self, **changes):
        next(r for r in self.rows if r[".id"] == changes[".id"]).update(changes)

    def remove(self, *ids):
        self.rows[:] = [r for r in self.rows if r[".id"] not in ids]

    def __call__(self, command, **args):
        user = next(u for u in self.api.path("ip", "hotspot", "user") if u["name"] == args["user"])
        assert command == "login" and user["password"] == args["password"]
        self.add(**{"user": args["user"], "mac-address": args["mac-address"], "address": args["ip"]})
        return iter(())


class FakeRouter:
    def __init__(self):
        self.tables, self.next_id, self.closed = {}, 0, False

    def path(self, *parts):
        return FakePath(self, "/".join(parts))

    def close(self):
        self.closed = True


class RouterTests(SimpleTestCase):
    def setUp(self):
        self.fake = FakeRouter()
        patcher = patch("hotspot.router.connect", return_value=self.fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def online(self):
        return [d["mac-address"] for d in self.fake.path("ip", "hotspot", "active")]

    def test_login_puts_the_device_online_with_its_speed_limit(self):
        router.login_device("sub-1", "2M/2M", PHONE, "10.10.10.20")
        self.assertEqual(self.online(), [PHONE])
        profile = list(self.fake.path("ip", "hotspot", "user", "profile"))[0]
        self.assertEqual(profile["rate-limit"], "2M/2M")
        self.assertTrue(self.fake.closed)

    def test_second_device_replaces_the_first(self):
        router.login_device("sub-1", "2M/2M", PHONE, "10.10.10.20")
        router.login_device("sub-1", "2M/2M", LAPTOP, "10.10.10.21")
        self.assertEqual(self.online(), [LAPTOP])

    def test_other_packages_are_not_disconnected(self):
        router.login_device("sub-1", "2M/2M", PHONE, "10.10.10.20")
        router.login_device("sub-2", "2M/2M", LAPTOP, "10.10.10.21")
        self.assertEqual(router.logout_user("sub-1"), 1)
        self.assertEqual(self.online(), [LAPTOP])

    def test_unreachable_router_gives_a_router_error(self):
        with patch("hotspot.router.connect", side_effect=TimeoutError("timed out")):
            with self.assertRaises(router.RouterError):
                router.logout_user("sub-1")
