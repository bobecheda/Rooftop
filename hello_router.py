"""Stage 0 check: prove the laptop can talk to the MikroTik router over the RouterOS API."""
import os
import sys
from dotenv import load_dotenv
from librouteros import connect
from librouteros.exceptions import TrapError
load_dotenv()
HOST = os.getenv("ROUTER_HOST")
USER = os.getenv("ROUTER_USER")
PASSWORD = os.getenv("ROUTER_PASSWORD")
def main() -> None:
    try:
        api = connect(host=HOST, username=USER, password=PASSWORD, port=8728, timeout=5)
    except TrapError as err:
        sys.exit(f"Router refused the login: {err}")
    except OSError as err:
        sys.exit(f"Could not reach {HOST}:8728 - {err}")
    resource = next(iter(api.path("system", "resource")))
    print("Connected to the router")
    print(f"  Board:       {resource.get('board-name')}")
    print(f"  RouterOS:    {resource.get('version')}")
    print(f"  Uptime:      {resource.get('uptime')}")
    print(f"  Free memory: {int(resource.get('free-memory', 0)) // 1024} KiB")
    servers = list(api.path("ip", "hotspot"))
    print(f"  Hotspot servers: {[s.get('name') for s in servers] or 'none yet'}")
    active = list(api.path("ip", "hotspot", "active"))
    print(f"  Devices logged in to the hotspot: {len(active)}")
    api.close()
if __name__ == "__main__":
    main()
