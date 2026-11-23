# Running Linguify as a hosted system (this PC)

Everything here only touches the `Linguify new` folder.

```
Browser ──► gateway :8080 ──┬─ / ...............► web client (linguify-frontend-web-main\dist)
                            ├─ /api/auth .......► identity      127.0.0.1:5001  (MySQL)
                            ├─ /api/session ....► orchestrator  127.0.0.1:5002  (MongoDB, Gemini)
                            ├─ /api/assessment .► assessment    127.0.0.1:5003  (Whisper, Gemini)
                            ├─ /api/learning ...► learning      127.0.0.1:5004  (MySQL, Gemini)
                            └─ /api/portal, /api/billing ► portal 127.0.0.1:5005 (MySQL)
```

The services run on the Waitress production server and listen on 127.0.0.1 only; the gateway is the
single public address and never forwards `/internal/...` endpoints.

## Start and stop

```powershell
cd "C:\Linguify\Linguify new\hosting"
powershell -ExecutionPolicy Bypass -File start_linguify.ps1          # start (builds the client the first time)
powershell -ExecutionPolicy Bypass -File start_linguify.ps1 -Build   # rebuild the client after changing src
powershell -ExecutionPolicy Bypass -File stop_linguify.ps1           # stop
```

Open <http://127.0.0.1:8080>. Health of every service: <http://127.0.0.1:8080/health>.
Logs: `hosting\logs\<service>.log`. MySQL80 and MongoDB must be running (Windows services).

## First administrator and demo data

```powershell
cd "C:\Linguify\Linguify new"
linguify-identity-svc--main\.venv\Scripts\python.exe tools\admin\create_admin.py you@example.com "Your Name"
linguify-identity-svc--main\.venv\Scripts\python.exe tools\demo\demo_data.py seed    # optional demo accounts
linguify-identity-svc--main\.venv\Scripts\python.exe tools\demo\demo_data.py clean   # remove them again
```

Log in with the admin account at <http://127.0.0.1:8080/login>; it opens the admin console (`/admin`).
New teacher and recruiter accounts wait there for approval (set `STAFF_APPROVAL_REQUIRED=false` in the identity
`.env` to switch approval off for a demonstration).

## Settings

`python make_env.py` writes the `.env` of each service from the original folders in `C:\Linguify`
(read only), with DEBUG off, 127.0.0.1 addresses, one shared `INTERNAL_API_KEY`, and the client's
`.env.production`. Re-run it only if the original keys change; it keeps the existing internal key.

The portal is set to `BILLING_DEV_MODE=true` because no PayHere merchant account is configured:
orders complete without payment. Add `PAYHERE_MERCHANT_ID` / `PAYHERE_MERCHANT_SECRET` to the portal
`.env` and set `BILLING_DEV_MODE=false` to take real payments (PayHere also needs a public HTTPS address).

## Other devices

Phones and laptops on the same Wi-Fi can open `http://<this PC's IP>:8080` (allow Python through
Windows Firewall when asked). Browsers only allow the microphone on `https://` or `localhost`, so
recording a speaking answer from another device needs an HTTPS address, e.g. a tunnel.
