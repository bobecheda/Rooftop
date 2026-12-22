\# Development log



\## 21 Dec 2026 - Stage 0

\- Installed Python 3.13.1, Git 2.51, PostgreSQL 19, Django 6.1, librouteros 4.2.2.

\- Created a restricted router user (backend, group api-backend: api, read, write, test).

\- hello\_router.py connected to the hAP lite over the API (port 8728): RouterOS 6.49.23.

\- Problem: first login failed with "invalid user name or password". Fixed by resetting the backend password and matching it in .env.

## 21 Dec 2026 - Stage 0: hotspot on the router

\- Backed up the default configuration first (/export file=backup-before-hotspot).

\- Created a separate student network: bridge-hotspot with two open virtual

&#x20; access points, Hostel-BlockA and Hostel-BlockB, on wlan1 (channel 11, 2462 MHz).

\- Added bridge-hotspot to the LAN interface list so students' phones can use

&#x20; the router's DNS (needed for the login redirect).

\- Ran /ip hotspot setup: network 10.10.10.1/24, DHCP pool 10.10.10.10-250,

&#x20; DNS name login.hostel.lan, test user "test".

\- Security: hotspot users blocked from private networks (192.168.0.0/16,

&#x20; 172.16.0.0/12), so they cannot reach the household network or the lab.

&#x20; WinBox, SSH and API only accept connections from 192.168.88.0/24.

&#x20; Telnet and FTP disabled.

\- Disabled FastTrack so the queue tree will work in Stage 3.

\- Secured the management Wi-Fi: renamed to Lab-Admin with WPA2.

\- Problem: forgot part of the command for wlan-blockA, so it was created

&#x20; disabled with the wrong security profile. Fixed with

&#x20; /interface wireless set wlan-blockA security-profile=open-hotspot disabled=no.

\- Test: phone joined Hostel-BlockA, saw "Sign in to network", logged in and

&#x20; got internet. hello\_router.py showed 1 device logged in.

\- Open issue: speed on the hotspot was only about 75 kbps. Next step is to

&#x20; compare speeds directly on Swiftspot, on Lab-Admin, and on the hotspot to

&#x20; find where the speed is lost.

## 22 Dec 2026 - Stage 1: portal, payments and router login
- Built the database models, captive portal and payment simulator.
- Connected the portal to the router: paying now puts a real phone online.
- Turning Wi-Fi off and on reconnects the same device without paying again.
- Problem found on a real phone: Android closed the sign-in window as soon as
  the internet worked, before the PIN could be read.
- Fix: the PIN is shown first, and the student presses "Go online" after saving it.
- Design change: FR3 said login is automatic after payment. It now needs one tap.