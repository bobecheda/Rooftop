"""Try the router functions by hand, with a real phone on the hotspot.

python manage.py router_login 10.10.10.10            puts the device online
python manage.py router_login 10.10.10.10 --logout   disconnects it again
"""
from django.core.management.base import BaseCommand, CommandError

from hotspot import router

TEST_USER = "api-test"


class Command(BaseCommand):
    help = "Log a hotspot device in or out through the RouterOS API."

    def add_arguments(self, parser):
        parser.add_argument("ip", help="The device's hotspot IP address, e.g. 10.10.10.10")
        parser.add_argument("--logout", action="store_true")

    def handle(self, *args, ip, logout, **options):
        try:
            if logout:
                count = router.logout_user(TEST_USER)
                self.stdout.write(f"Disconnected {count} device(s).")
                return

            with router.router_api() as api:
                host = router.find_host_by_ip(api, ip)
            if host is None:
                raise CommandError(f"No device with address {ip} is on the hotspot.")

            mac = host["mac-address"]
            router.login_device(TEST_USER, "2M/2M", mac, ip)
        except router.RouterError as err:
            raise CommandError(f"Router: {err}") from err
        self.stdout.write(self.style.SUCCESS(f"{mac} ({ip}) is now online."))
