\# Development log



\## 21 Dec 2026 - Stage 0

\- Installed Python 3.13.1, Git 2.51, PostgreSQL 19, Django 6.1, librouteros 4.2.2.

\- Created a restricted router user (backend, group api-backend: api, read, write, test).

\- hello\_router.py connected to the hAP lite over the API (port 8728): RouterOS 6.49.23.

\- Problem: first login failed with "invalid user name or password". Fixed by resetting the backend password and matching it in .env.

