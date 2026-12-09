"""Checks of the account settings every role has (about 30 seconds, no AI calls): profile and @username, sign-in
with the username, profile photo processing, password policy and change, ending other sessions in every service,
sign-in history and throttling, e-mail preferences, e-mail change, "Download my data" and account deletion.
Temporary accounts are removed at the end.

usage (from "Linguify new"; the system must be running):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\qa\\account_test.py [http://127.0.0.1:8080]
"""
import io
import json
import os
import sys
import uuid

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDENTITY = os.path.join(ROOT, "linguify-identity-svc--main")
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"
TAG = uuid.uuid4().hex[:6]
sys.path.insert(0, IDENTITY)
os.chdir(IDENTITY)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(IDENTITY, ".env"))
from app import create_app  # noqa: E402
from app.models import db, User  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

app = create_app()
results, created = [], []
PW = "Speak-Clearly-2026"


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail not in ("", None) else ""), flush=True)


def make_user(role, name):
    email = f"qa-{name.lower()}-{TAG}@linguify.test"
    with app.app_context():
        u = User(email=email, password_hash=generate_password_hash(PW), role=role, pathway="IELTS", is_verified=True,
                 full_name=f"{name} Tester")
        db.session.add(u)
        db.session.commit()
        created.append(u.id)
        return u.id, email


def login(ident, pw=PW):
    return requests.post(f"{BASE}/api/auth/login", json={"email": ident, "password": pw})


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


try:
    uid, email = make_user("Working Professional", "Nimal")
    tid, temail = make_user("Teacher", "Tara")
    aid, aemail = make_user("Admin", "Ada")
    tok = login(email).json()["token"]

    # --- profile and username --------------------------------------------------------------------------------
    r = requests.put(f"{BASE}/api/auth/profile", headers=H(tok), json={
        "full_name": "Nimal Perera", "username": f"Nimal.{TAG}", "headline": "Customer service lead",
        "bio": "Preparing for interviews.", "country": "Sri Lanka"})
    u = r.json().get("user", {})
    check("profile saved; username stored in lower case", r.status_code == 200 and u.get("username") == f"nimal.{TAG}"
          and u.get("headline") == "Customer service lead", u.get("username"))
    for bad, why in (("ab", "too short"), ("admin", "reserved"), ("bad name", "space"), ("-x-y", "starts with -")):
        r = requests.put(f"{BASE}/api/auth/profile", headers=H(tok), json={"username": bad})
        check(f"username refused ({why})", r.status_code == 400 and r.json().get("field") == "username", r.json().get("error"))
    ttok = login(temail).json()["token"]
    r = requests.put(f"{BASE}/api/auth/profile", headers=H(ttok), json={"username": f"nimal.{TAG}"})
    check("a username cannot be taken twice", r.status_code == 400 and "taken" in r.json().get("error", ""))
    r = requests.get(f"{BASE}/api/auth/username-available", headers=H(ttok), params={"u": f"tara.{TAG}"}).json()
    check("availability check", r.get("available") is True)
    r = requests.put(f"{BASE}/api/auth/profile", headers=H(ttok), json={"institution": "Royal College", "full_name": ""})
    check("the name cannot be emptied", r.status_code == 400)
    r = login(f"@nimal.{TAG}")
    check("sign-in with the @username", r.status_code == 200 and r.json()["user"]["id"] == uid)

    # --- profile photo ---------------------------------------------------------------------------------------
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (900, 600), (79, 70, 229)).save(buf, "JPEG")
    r = requests.put(f"{BASE}/api/auth/profile/avatar", headers=H(tok),
                     files={"avatar": ("me.jpg", buf.getvalue(), "image/jpeg")})
    ver = r.json().get("user", {}).get("avatar_version")
    check("photo uploaded", r.status_code == 200 and ver, ver)
    img = requests.get(f"{BASE}/api/auth/avatar/{uid}")
    pic = Image.open(io.BytesIO(img.content)) if img.status_code == 200 else None
    check("photo re-encoded as a 256 x 256 WebP with a long cache", pic is not None and pic.format == "WEBP"
          and pic.size == (256, 256) and "immutable" in img.headers.get("Cache-Control", ""), pic and pic.size)
    r = requests.put(f"{BASE}/api/auth/profile/avatar", headers=H(tok),
                     files={"avatar": ("x.jpg", b"<script>alert(1)</script>", "image/jpeg")})
    check("a file that is not an image is refused", r.status_code == 400)
    requests.delete(f"{BASE}/api/auth/profile/avatar", headers=H(tok))
    check("photo removed", requests.get(f"{BASE}/api/auth/avatar/{uid}").status_code == 404)

    # --- password policy and change ---------------------------------------------------------------------------
    r = requests.put(f"{BASE}/api/auth/account/password", headers=H(tok),
                     json={"current_password": "wrong-one", "new_password": "Another-Good-One-9"})
    check("password change needs the current password", r.status_code == 400 and r.json().get("field") == "current_password")
    for bad in ("short", "password123", f"nimal.{TAG}-x", "aaaaaaaaaa"):
        r = requests.put(f"{BASE}/api/auth/account/password", headers=H(tok),
                         json={"current_password": PW, "new_password": bad})
        check(f"weak password refused ({bad[:12]})", r.status_code == 400 and r.json().get("field") == "new_password",
              r.json().get("error"))
    old_tok = tok
    r = requests.put(f"{BASE}/api/auth/account/password", headers=H(tok),
                     json={"current_password": PW, "new_password": "Another-Good-One-9"})
    tok = r.json().get("token")
    check("password changed; this device gets a new token", r.status_code == 200 and tok)
    check("the old session ends in the identity service",
          requests.get(f"{BASE}/api/auth/profile", headers=H(old_tok)).status_code == 401)
    check("the old session ends in the other services too",
          requests.get(f"{BASE}/api/learning/dashboard", headers=H(old_tok)).status_code == 401)
    check("the new session works", requests.get(f"{BASE}/api/learning/dashboard", headers=H(tok)).status_code == 200)
    check("sign-in with the new password", login(email, "Another-Good-One-9").status_code == 200)
    PWN = "Another-Good-One-9"

    # --- sign out everywhere, history, throttling ----------------------------------------------------------------
    other = login(email, PWN).json()["token"]
    r = requests.post(f"{BASE}/api/auth/account/signout-others", headers=H(tok))
    tok = r.json().get("token")
    check("sign out everywhere: the other device is signed out",
          requests.get(f"{BASE}/api/auth/profile", headers=H(other)).status_code == 401
          and requests.get(f"{BASE}/api/auth/profile", headers=H(tok)).status_code == 200)
    login(email, "not-my-password")
    sec = requests.get(f"{BASE}/api/auth/account/security", headers=H(tok)).json()
    ins = sec.get("sign_ins", [])
    check("sign-in history with failed attempts and a shortened address",
          any(not e["success"] for e in ins) and any(e["success"] for e in ins)
          and all((e.get("ip") or "x").endswith((".x", "…")) or e.get("ip") in (None, "") for e in ins),
          [(e["success"], e["ip"], e["agent"]) for e in ins[:3]])
    ghost = f"nobody-{TAG}@linguify.test"
    codes = [login(ghost, "x").status_code for _ in range(11)]
    check("sign-in throttled after 10 failures", codes[-1] == 429, codes[-3:])

    # --- e-mail preferences ----------------------------------------------------------------------------------------
    n = requests.get(f"{BASE}/api/auth/account/notifications", headers=H(tok)).json().get("notify", {})
    check("e-mail preferences with defaults", n.get("recruiter_requests") is True and n.get("product_updates") is False)
    n = requests.put(f"{BASE}/api/auth/account/notifications", headers=H(tok),
                     json={"recruiter_requests": False, "unknown": True}).json().get("notify", {})
    check("a preference can be switched off; unknown keys ignored", n.get("recruiter_requests") is False and "unknown" not in n)

    # --- e-mail change --------------------------------------------------------------------------------------------
    r = requests.post(f"{BASE}/api/auth/account/email", headers=H(tok), json={"new_email": temail, "password": PWN})
    check("e-mail change: an address in use is refused", r.status_code == 409)
    r = requests.post(f"{BASE}/api/auth/account/email", headers=H(tok), json={"new_email": f"x-{TAG}@linguify.test",
                                                                                "password": "wrong"})
    check("e-mail change needs the password", r.status_code == 400 and r.json().get("field") == "password")
    new_email = f"nimal-new-{TAG}@linguify.test"
    r = requests.post(f"{BASE}/api/auth/account/email", headers=H(tok), json={"new_email": new_email, "password": PWN})
    check("e-mail change: a code is sent to the new address", r.status_code == 200, r.json().get("sent_to"))
    code = r.json().get("dev_code")
    r2 = requests.post(f"{BASE}/api/auth/account/email/confirm", headers=H(tok), json={"code": "000000"})
    check("a wrong code is refused", r2.status_code == 400)
    if code:
        r2 = requests.post(f"{BASE}/api/auth/account/email/confirm", headers=H(tok), json={"code": code})
        tok = r2.json().get("token", tok)
        check("the new address works for sign-in", r2.status_code == 200 and login(new_email, PWN).status_code == 200)
        email = new_email
    else:
        print("   (mail is configured: the code went by e-mail, so the confirmation step was not run here)")

    # --- data export and deletion ------------------------------------------------------------------------------------
    r = requests.get(f"{BASE}/gw/api/portal/account/export", headers=H(tok))
    data = r.json() if r.status_code == 200 else {}
    check("Download my data: one JSON file from every service", r.status_code == 200
          and data.get("identity", {}).get("account", {}).get("id") == uid and "learning" in data
          and "portal" in data and "password_hash" not in json.dumps(data), list(data.keys()))
    atok = login(aemail).json()["token"]
    r = requests.post(f"{BASE}/gw/api/portal/account/delete", headers=H(atok), json={"password": PW, "confirm": "DELETE"})
    check("an administrator cannot delete their own account here", r.status_code == 400)
    r = requests.post(f"{BASE}/gw/api/portal/account/delete", headers=H(tok), json={"password": "wrong", "confirm": "DELETE"})
    check("deletion needs the password", r.status_code == 400 and r.json().get("field") == "password")
    r = requests.post(f"{BASE}/gw/api/portal/account/delete", headers=H(tok), json={"password": PWN, "confirm": "nope"})
    check("deletion needs the word DELETE", r.status_code == 400 and r.json().get("field") == "confirm")
    r = requests.post(f"{BASE}/gw/api/portal/account/delete", headers=H(tok), json={"password": PWN, "confirm": "DELETE"})
    check("the user deletes their account", r.status_code == 200 and r.json().get("status") == "erased", r.status_code)
    check("the account no longer signs in", login(email, PWN).status_code == 401)
    with app.app_context():
        check("the account row is gone", User.query.get(uid) is None)

    r = requests.post(f"{BASE}/api/auth/register", json={"email": f"z-{TAG}@linguify.test", "password": "password123",
                                                          "role": "Working Professional", "otp": "123456"})
    check("registration refuses a common password", r.status_code == 400 and "common" in r.json().get("error", ""),
          r.json().get("error"))
except Exception:
    import traceback
    traceback.print_exc()
    results.append(False)
finally:
    with app.app_context():
        ids = ",".join(f"'{i}'" for i in created)
        for sql in (f"DELETE FROM login_events WHERE user_id IN ({ids})", f"DELETE FROM admin_audit WHERE target_id IN ({ids})",
                    f"DELETE FROM users WHERE id IN ({ids})"):
            try:
                db.session.execute(db.text(sql))
                db.session.commit()
            except Exception as e:  # noqa: BLE001
                db.session.rollback()
                print("cleanup:", str(e)[:100])
    print(f"\n{sum(results)} of {len(results)} checks passed")
    sys.exit(0 if results and all(results) else 1)
