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

**Pilot mode.** `PILOT_NO_LIMITS=true` in the portal `.env`:
- Plans, prices (LKR and USD) and the Upgrade buttons are shown as usual.
- No assessment or recruiter limit is enforced. Usage is still counted.
- The admin overview shows a "Pilot mode is on" notice.
- To end the pilot, set it to `false` and restart.

**Encryption key.** `DATA_ENCRYPTION_KEY` in the portal `.env` encrypts messages, review notes, contact messages and CVs.
- `set_encryption_key.ps1` creates it once.
- Back the line up separately from database backups, and never change it.
- See `ADMIN_PRIVACY.md` for what administrators can and cannot see.

**Public address (LinkedIn).** `PUBLIC_WEB_URL` is the address used in shareable profile and credential links.
- LinkedIn's *Licenses & certifications → Credential URL* rejects `127.0.0.1`, `localhost` and private network addresses as invalid.
- When Linguify has a public HTTPS address (a domain, or an HTTPS tunnel to this PC), run `.\set_public_url.ps1 https://your-address` and restart.
- Until then, learners see a note in *Settings → Career profile*, and the "Add to LinkedIn" button stays hidden.

## Other devices

Phones and laptops on the same Wi-Fi can open `http://<this PC's IP>:8080` (allow Python through
Windows Firewall when asked). Browsers only allow the microphone on `https://` or `localhost`, so
recording a speaking answer from another device needs an HTTPS address, e.g. a tunnel.

## Public link (Cloudflare Tunnel)

Linguify runs on this PC. Cloudflare publishes only the website on your own domain, over HTTPS, so it works on any phone, tablet or laptop, microphone included. No router port is opened and the PC's address is not shown. Data stays where it is.

**One-time setup:**
1. Create a Cloudflare account and buy a domain in *Domain Registration → Register Domains* (or add a domain you own).
2. Sign cloudflared in, then choose the domain in the browser and click Authorize:
   `& 'C:\Program Files (x86)\cloudflared\cloudflared.exe' tunnel login`
3. Run `powershell -ExecutionPolicy Bypass -File hosting\setup_tunnel.ps1 -Hostname your-domain.com`

**What the setup leaves running (for this Windows user, at sign-in):**

| Task | Does |
|---|---|
| Linguify | starts the services local-only (`launch_linguify.ps1`) |
| Linguify Tunnel | connects the tunnel; restarted by Windows if it stops |
| Linguify Watchdog | every 5 minutes: restarts Linguify after two failed health checks, restarts the tunnel if it stopped. Log: `hosting\logs\watchdog.log` |

The PC must stay on, signed in and online. The setup turns off sleep while plugged in. Pause Windows Update during the pilot (Settings → Windows Update → Pause).

**Safety:**
- Only `127.0.0.1:8080` is published. The gateway refuses every `/internal/` path, and databases and service ports are not reachable from the internet.
- The gateway passes each visitor's own address (Cloudflare's `CF-Connecting-IP`, trusted only from this PC) to the services. Per-address limits (contact form, password reset) therefore apply per visitor, not to everyone together.
- `FLASK_ENV=production` in the identity `.env`: sign-up codes are never shown on screen.

**Backups:** `powershell -ExecutionPolicy Bypass -File hosting\backup_linguify.ps1`
- Saves MySQL, MongoDB and the `.env` files to `C:\Linguify\backups\<date>`. The newest 14 are kept.
- Run it daily during the pilot and before any change.
- Backups hold personal data and the encryption key: keep them off git and shared folders.

**Stop publishing:** disable the task *Linguify Tunnel* (or run `Stop-ScheduledTask 'Linguify Tunnel'` and stop `cloudflared`). The site goes offline and the data stays.

## Free public link without a domain (Quick Tunnel), used for the pilot

`powershell -ExecutionPolicy Bypass -File hosting\quick_tunnel.ps1 -Install`
- Gives a free `https://<words>.trycloudflare.com` link. No account is needed.
- Sets `PUBLIC_WEB_URL` to that link and restarts Linguify.
- Creates the scheduled tasks *Linguify* (at sign-in) and *Linguify Watchdog* (every 5 minutes), and turns off sleep while the PC is plugged in.

**The current link** is in `hosting\logs\public_link.txt`.
- It stays the same while cloudflared keeps running.
- After a PC restart, or if the tunnel stops, the watchdog starts a new tunnel within 5 minutes. That tunnel has a **new** link (written to `public_link.txt` and `logs\watchdog.log`), which must be shared again.
- Running `quick_tunnel.ps1` by hand also makes a new link.

**Limits:**
- Cloudflare gives no uptime guarantee.
- At most 200 requests can be in progress at once.
- A request is cut off after 100 seconds. A speaking-test answer normally takes well under that; many people submitting at the same moment queue up on this PC.

**Moving to a permanent domain later:** stop the quick tunnel (`Stop-Process -Name cloudflared`), then follow "Public link (Cloudflare Tunnel)" above. The watchdog switches to the *Linguify Tunnel* task automatically.

**No pop-up windows:** every scheduled task starts through `hosting\run_hidden.vbs` (`wscript.exe`), so neither PowerShell nor cloudflared opens or flashes a window. (`-WindowStyle Hidden` alone still flashes a console briefly.)
