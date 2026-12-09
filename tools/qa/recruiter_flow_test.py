"""Checks of the learner-recruiter evidence layer through the gateway (no Whisper or Gemini; about a minute):
organisation verification, purpose-bound shares and their access log, the requirement builder (standard setting
with a job-relatedness note and impact data), verifying applicants from share links, uncertainty-aware decisions
in a fair order, structured invitations, reports, requirement cards with interest signals, signed credentials.
Score records are written straight into the shared database; every test row is removed at the end.

usage (from "Linguify new"; the system must be running):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\qa\\recruiter_flow_test.py [http://127.0.0.1:8080]
"""
import json
import os
import sys
import uuid
from datetime import datetime, timedelta

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDENTITY = os.path.join(ROOT, "linguify-identity-svc--main")
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"
GW = f"{BASE}/gw/api/portal"
TAG = uuid.uuid4().hex[:6]
sys.path.insert(0, IDENTITY)
os.chdir(IDENTITY)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(IDENTITY, ".env"))
from app import create_app  # noqa: E402
from app.models import db, User  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

INTERNAL = {"X-Internal-Key": os.getenv("INTERNAL_API_KEY", "")}
app = create_app()
results, created = [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail not in ("", None) else ""), flush=True)


def make_user(role, name, visible=False, email=None):
    email = email or f"qa-{name.lower()}-{TAG}@linguify.test"
    with app.app_context():
        u = User(email=email, password_hash=generate_password_hash("QaPass!2026"), role=role, pathway="IELTS",
                 is_verified=True, full_name=f"{name} Tester", recruiter_visible=visible)
        db.session.add(u)
        db.session.commit()
        uid = u.id
    created.append(uid)
    tok = requests.post(f"{BASE}/api/auth/login", json={"email": email, "password": "QaPass!2026"}).json()["token"]
    return uid, {"Authorization": f"Bearer {tok}"}


def add_session(uid, scores, track="general", days_ago=1, competencies=None, screening=None):
    """One assessment of three parts, written as the assessment service stores it."""
    sid = str(uuid.uuid4())
    when = datetime.utcnow() - timedelta(days=days_ago)
    with app.app_context():
        for i, sc in enumerate(scores, 1):
            audit = {"track": track, "competencies": (competencies or {}).get(f"part_{i}"), "screening_id": screening}
            db.session.execute(db.text(
                "INSERT INTO user_progress (id, user_id, session_id, part, score, pathway, weakness, timestamp, "
                "criteria, audit, needs_review, transcript, question, feedback) VALUES (:id, :u, :s, :p, :sc, 'IELTS', "
                "'Linking ideas', :t, :c, :a, 0, 'QA answer', 'QA question?', 'QA')"),
                {"id": str(uuid.uuid4()), "u": uid, "s": sid, "p": f"part_{i}", "sc": sc,
                 "t": when + timedelta(minutes=5 * i), "c": json.dumps({"fluency_coherence": sc, "lexical_resource": sc,
                                                                        "grammar": sc}), "a": json.dumps(audit)})
        db.session.commit()
    return sid


try:
    # --- people -------------------------------------------------------------------------------------------------
    a_id, A = make_user("Working Professional", "Asha", visible=True)
    b_id, B = make_user("University Student", "Bimal")
    s_id, S = make_user("School Student", "Sara")
    r1_id, R1 = make_user("Recruiter", "Rukshan", email=f"qa-rukshan-{TAG}@qa-{TAG}.test")
    r2_id, R2 = make_user("Recruiter", "Ravi")
    WP = {"part_1": ["interview"], "part_2": ["experience"], "part_3": ["information_exchange", "meetings"]}
    for d in (40, 25, 10):
        add_session(a_id, [6.0, 6.5, 6.5], days_ago=d)
    add_session(a_id, [6.5, 6.0, 6.5], track="workplace", days_ago=5, competencies=WP)
    add_session(a_id, [7.0, 6.5, 6.5], track="workplace", days_ago=2, competencies=WP)
    add_session(b_id, [4.0, 4.5, 4.0], days_ago=3)

    # --- organisation verification (trust) -----------------------------------------------------------------------
    st = requests.get(f"{GW}/recruiter/status", headers=R2).json()
    check("unverified recruiter cannot contact learners", st.get("can_contact") is False
          and st.get("blocked_reason") == "unverified", st.get("blocked_reason"))
    check("unverified recruiter: no opted-in pool", requests.get(f"{GW}/recruiter/pool", headers=R2).status_code == 403)
    check("unverified recruiter: no candidate search", requests.get(f"{GW}/recruiter/candidates", headers=R2).status_code == 403)
    r = requests.put(f"{BASE}/api/auth/organisation", headers=R1, json={"name": f"QA Bank {TAG}",
                                                                        "website": f"https://www.qa-{TAG}.test",
                                                                        "registration": "PV 12345"})
    org = r.json().get("organisation", {})
    check("organisation submitted: work e-mail on the organisation's domain, not yet verified",
          org.get("submitted") and org.get("domain_match") and not org.get("verified"), org)
    r = requests.patch(f"{BASE}/api/auth/admin/users/{r1_id}", headers=INTERNAL, json={"org_verified": True})
    check("administrator verifies the organisation", r.status_code == 200
          and r.json()["user"]["organisation"]["verified"], r.status_code)
    r = requests.patch(f"{BASE}/api/auth/admin/users/{r2_id}", headers=INTERNAL, json={"org_verified": True})
    check("no verification without the organisation's details", r.status_code == 400, r.status_code)
    st = requests.get(f"{GW}/recruiter/status", headers=R1).json()
    check("verified recruiter can contact learners", st.get("can_contact") is True, st.get("blocked_reason"))

    # --- purpose-bound shares (learner) --------------------------------------------------------------------------
    r = requests.post(f"{BASE}/api/auth/shares", headers=A, json={"purpose": "application", "audience": "Ravi Ltd",
                                                                   "days": 30})
    g_app = r.json().get("grant", {})
    check("application share: purpose, audience, 30-day end, full reports by default",
          r.status_code == 201 and g_app.get("purpose") == "application" and g_app.get("expires_at")
          and g_app["settings"]["show_sessions"] is True, {k: g_app.get(k) for k in ("label", "expires_at")})
    r = requests.post(f"{BASE}/api/auth/shares", headers=A, json={"purpose": "application"})
    check("application share needs the organisation's name", r.status_code == 400, r.status_code)
    pub = requests.put(f"{BASE}/api/auth/share", headers=A, json={"enabled": True}).json()
    check("CV / LinkedIn link: levels only by default", pub.get("enabled") and pub["settings"]["show_sessions"] is False)
    lst = requests.get(f"{BASE}/api/auth/shares", headers=A).json().get("grants", [])
    check("learner sees every share", len(lst) == 2, len(lst))
    check("school student cannot create shares", requests.post(f"{BASE}/api/auth/shares", headers=S,
          json={"purpose": "application", "audience": "X"}).status_code == 403)

    # --- requirement builder: standard setting ------------------------------------------------------------------
    d = requests.get(f"{GW}/recruiter/descriptors", headers=R2, params={"role": "Customer Service Representatives"}).json()
    rec = d.get("recommendation", {})
    check("descriptors and the O*NET reference level", len(d.get("descriptors", [])) >= 20 and rec.get("level")
          and rec.get("source") == "onet", {k: rec.get(k) for k in ("level", "occupation")})
    r = requests.post(f"{GW}/recruiter/requirements", headers=R2, json={
        "role_title": "Customer Service Representatives", "descriptors": ["int_b2", "inf_b2b", "mtg_c2"]})
    check("a level far above the reference needs a job-relatedness note",
          r.status_code == 400 and r.json().get("code") == "justification_required", r.json().get("scales"))
    r = requests.post(f"{GW}/recruiter/requirements", headers=R2, json={
        "role_title": "Customer Service Representatives", "descriptors": ["int_b2", "inf_b2b"]})
    req2 = r.json().get("requirement", {})
    check("requirement from can-do statements: highest level per scale",
          r.status_code == 201 and req2.get("scale_levels") == {"interview": "B2", "information_exchange": "B2"},
          req2.get("scale_levels"))
    r = requests.post(f"{GW}/recruiter/requirements", headers=R2, json={
        "role_title": "Customer Service Representatives", "descriptors": ["int_b2"], "publish": True})
    check("an unverified recruiter cannot publish a card", r.status_code == 403, r.status_code)

    # --- verify applicants from their links (works without verification: the candidate gave the link) --------------
    link = f"{BASE}/p/{g_app.get('token')}"
    r = requests.post(f"{GW}/recruiter/requirements/{req2['id']}/applicants", headers=R2,
                      json={"links": f"{link}\nnot-a-link https://x.test/p/{'z' * 24}"})
    res = r.json().get("results", [])
    check("batch verification: the valid link is added, the others explained",
          r.status_code == 201 and [x["ok"] for x in res] == [True, False, False], [x.get("error") for x in res])
    apps = requests.get(f"{GW}/recruiter/requirements/{req2['id']}/applicants", headers=R2).json()
    item = (apps.get("items") or [{}])[0]
    dec = item.get("decision") or {}
    check("applicant decision per scale with uncertainty (meets / borderline / below)",
          dec.get("overall") in ("meets", "borderline", "below", "incomplete")
          and all("interval" in x or x["status"] == "not_assessed" for x in dec.get("rows", [])),
          [(x["key"], x["status"], x.get("interval")) for x in dec.get("rows", [])])
    check("applicant shown with the name the share allows and its purpose",
          item.get("name") == "Asha Tester" and (item.get("share") or {}).get("purpose") == "application")
    imp = requests.post(f"{GW}/recruiter/requirements/impact", headers=R2,
                        json={"requirement_id": req2["id"], "scale_levels": {"interview": "C1"}}).json()
    check("impact data for the recruiter's applicants (pool only for verified organisations)",
          (imp.get("applicants") or {}).get("total") == 1 and imp.get("pool") is None, imp.get("applicants"))
    views = requests.get(f"{BASE}/api/auth/shares/{g_app['id']}/views", headers=A).json().get("views", [])
    check("the learner's access log names the recruiter who checked the link",
          any(v["what"] == "verify" and v["viewer"] == "Ravi Tester" for v in views), [v["what"] for v in views])
    requests.delete(f"{BASE}/api/auth/shares/{g_app['id']}", headers=A)
    apps = requests.get(f"{GW}/recruiter/requirements/{req2['id']}/applicants", headers=R2).json()
    item = (apps.get("items") or [{}])[0]
    check("revoking the share ends the recruiter's access at once",
          item.get("active") is False and item.get("decision") is None and item.get("name") == "Share ended")

    # --- the opted-in pool: grouped, never ranked by score; no e-mail probing ---------------------------------------
    c1 = requests.get(f"{GW}/recruiter/candidates", headers=R1, params={"role": "Customer Service Representatives"}).json()
    c2 = requests.get(f"{GW}/recruiter/candidates", headers=R1, params={"role": "Customer Service Representatives",
                                                                        "email": f"qa-asha-{TAG}@linguify.test"}).json()
    check("no e-mail search: the e-mail parameter does not filter the pool",
          len(c1.get("candidates", [])) == len(c2.get("candidates", [])) and len(c1["candidates"]) > 0,
          len(c1.get("candidates", [])))
    me = next((c for c in c1["candidates"] if c["user_id"] == a_id), None)
    check("pool: masked e-mail and a decision for every candidate", me and "*" in me["email"] and me.get("decision"))
    ranks = [{"meets": 0, "borderline": 1, "incomplete": 2, "below": 3}.get(c["decision"]["overall"], 4)
             for c in c1["candidates"]]
    check("pool is grouped by decision, not sorted by score", ranks == sorted(ranks), ranks[:10])
    r = requests.post(f"{GW}/recruiter/requirements", headers=R1, json={
        "role_title": "Customer Service Representatives", "descriptors": ["int_b2", "inf_b2"], "publish": True,
        "job_url": "https://careers.qa.test/csr", "location": "Colombo", "days": 30})
    req1 = r.json().get("requirement", {})
    check("verified recruiter publishes a requirement card", r.status_code == 201 and req1.get("open"), r.status_code)
    pool = requests.get(f"{GW}/recruiter/pool", headers=R1, params={"requirement_id": req1.get("id")}).json()
    check("pool against a requirement: counts by decision", pool.get("counts", {}).get("total", 0) >= 1
          and "measurement" in pool, pool.get("counts"))

    # --- structured invitations instead of messages -----------------------------------------------------------------
    r = requests.post(f"{GW}/recruiter/invitations", headers=R2, json={"candidate_id": a_id, "kind": "contact"})
    check("unverified recruiter cannot send requests", r.status_code == 403, r.status_code)
    r = requests.post(f"{GW}/recruiter/invitations", headers=R1, json={"candidate_id": a_id, "kind": "reports",
                                                                        "requirement_id": req1.get("id"),
                                                                        "message": "We would like to see your answers."})
    inv_reports = r.json().get("invitation", {})
    check("verified recruiter requests the full reports", r.status_code == 201, r.status_code)
    r = requests.post(f"{GW}/recruiter/invitations", headers=R1, json={"candidate_id": a_id, "kind": "reports"})
    check("no duplicate open request", r.status_code == 409, r.status_code)
    hist = requests.get(f"{GW}/recruiter/candidate/{a_id}/history", headers=R1).json()
    check("before acceptance the recruiter sees scores only", hist.get("sessions_shared") is False)
    inbox = requests.get(f"{GW}/student/invitations", headers=A).json().get("invitations", [])
    mine = next((i for i in inbox if i["id"] == inv_reports.get("id")), {})
    check("learner sees who asks: organisation and its verification",
          (mine.get("recruiter") or {}).get("verified") is True
          and (mine.get("recruiter") or {}).get("organisation") == f"QA Bank {TAG}", mine.get("recruiter"))
    requests.post(f"{GW}/student/invitations/{inv_reports.get('id')}/respond", headers=A, json={"accept": True})
    hist = requests.get(f"{GW}/recruiter/candidate/{a_id}/history", headers=R1).json()
    check("after acceptance the full session reports open for this recruiter only", hist.get("sessions_shared") is True)
    hist2 = requests.get(f"{GW}/recruiter/candidate/{a_id}/history", headers=R2)
    check("another recruiter still sees no answers (or no access)", hist2.status_code == 404
          or hist2.json().get("sessions_shared") is False, hist2.status_code)
    r = requests.post(f"{GW}/recruiter/invitations", headers=R1, json={"candidate_id": a_id, "kind": "contact"})
    inv_c = r.json().get("invitation", {})
    rec_view = requests.get(f"{GW}/recruiter/candidate/{a_id}/recommendations", headers=R1).json()
    check("contact details hidden until accepted", rec_view.get("contact") is None and rec_view.get("decision"))
    requests.post(f"{GW}/student/invitations/{inv_c.get('id')}/respond", headers=A, json={"accept": True})
    rec_view = requests.get(f"{GW}/recruiter/candidate/{a_id}/recommendations", headers=R1).json()
    check("contact details released after acceptance", (rec_view.get("contact") or {}).get("email", "").startswith("qa-asha"))

    # --- requirement cards and interest signals --------------------------------------------------------------------
    opp = requests.get(f"{GW}/student/opportunities", headers=A).json()
    card = next((c for c in opp.get("cards", []) if c["id"] == req1.get("id")), None)
    check("opted-in learner sees the card with the verified organisation and their own decision",
          card and card["recruiter"]["verified"] and card.get("decision"), opp.get("signals_left"))
    left = opp.get("signals_left")
    r = requests.post(f"{GW}/student/opportunities/{req1.get('id')}/interest", headers=A)
    check("interest signal uses one of the month's signals", r.status_code == 201
          and r.json().get("signals_left") == left - 1, r.json())
    apps = requests.get(f"{GW}/recruiter/requirements/{req1['id']}/applicants", headers=R1,
                        params={"source": "interest"}).json()
    check("the interested candidate reaches the recruiter's list", any(i["candidate_id"] == a_id and i["active"]
                                                                       for i in apps.get("items", [])))
    check("a learner who is not visible is not offered cards",
          requests.get(f"{GW}/student/opportunities", headers=B).json().get("opted_in") is False)
    r = requests.post(f"{GW}/recruiter/requirements/{req1['id']}/screen", headers=R1,
                      json={"candidate_ids": [a_id], "message": "Please take this short task."})
    check("screening task sent to the interested candidate (batch)", r.json().get("sent") == 1, r.json().get("results"))
    scr = requests.get(f"{GW}/student/screenings", headers=A).json().get("screenings", [])
    check("the learner's screening task shows the verified organisation",
          scr and (scr[0].get("recruiter") or {}).get("verified") is True)

    # --- reports -------------------------------------------------------------------------------------------------
    r = requests.post(f"{GW}/student/report-recruiter", headers=B, json={"recruiter_id": r1_id, "reason": "scam"})
    check("a learner can report only a recruiter who contacted them", r.status_code == 404, r.status_code)
    r = requests.post(f"{GW}/student/report-recruiter", headers=A, json={"recruiter_id": r1_id, "reason": "misleading",
                                                                          "detail": "QA report"})
    check("learner reports a recruiter", r.status_code == 201, r.status_code)
    st = requests.get(f"{GW}/recruiter/status", headers=R1).json()
    check("open reports are counted for the administrator", st.get("open_reports") == 1, st.get("open_reports"))

    # --- signed credentials --------------------------------------------------------------------------------------
    r = requests.post(f"{BASE}/api/learning/credentials", headers=A, json={"name": "full"})
    cred = r.json().get("credential", {})
    check("learner issues a profile credential with a code", r.status_code == 201
          and cred.get("code", "").startswith("LGF-"), cred.get("code"))
    v = requests.get(f"{GW}/public/verify/{cred.get('code')}").json()
    check("anyone can verify it: valid, signature checks, levels shown",
          v.get("status") == "valid" and v.get("signature_valid") is True
          and (v.get("payload") or {}).get("workplace"), {k: v.get(k) for k in ("status", "signature_valid")})
    check("credential in W3C Verifiable Credential shape", "VerifiableCredential" in
          ((v.get("credential") or {}).get("type") or []) and (v.get("credential") or {}).get("proof"))
    key = requests.get(f"{GW}/public/verify-key").json()
    check("the public key is published (JWK, Ed25519)", (key.get("keys") or [{}])[0].get("crv") == "Ed25519")
    try:  # the signature checks outside Linguify with the public key alone
        import base64
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        unb = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))  # noqa: E731
        text = json.dumps(v["payload"], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        Ed25519PublicKey.from_public_bytes(unb(key["keys"][0]["x"])).verify(unb(v["credential"]["proof"]["proofValue"]),
                                                                            text.encode())
        check("independent check of the signature with the public key", True)
    except ImportError:
        check("independent check of the signature (cryptography not installed here: skipped)", True)
    except Exception as e:
        check("independent check of the signature with the public key", False, e)
    r = requests.get(f"{BASE}/api/learning/report.pdf", headers=A)
    creds = requests.get(f"{BASE}/api/learning/credentials", headers=A).json().get("credentials", [])
    check("a downloaded PDF carries its own credential", r.status_code == 200 and any(c["kind"] == "progress_report"
                                                                                    for c in creds))
    requests.delete(f"{BASE}/api/learning/credentials/{cred.get('code')}", headers=A)
    v = requests.get(f"{GW}/public/verify/{cred.get('code')}").json()
    check("a revoked credential says so", v.get("status") == "revoked")
    check("an unknown code is not found", requests.get(f"{GW}/public/verify/LGF-AAAA-AAAA").status_code == 404)
except Exception:
    import traceback
    traceback.print_exc()
    results.append(False)
finally:
    with app.app_context():
        ids = ",".join(f"'{i}'" for i in created)
        if ids:
            grants = f"SELECT id FROM share_grants WHERE user_id IN ({ids})"
            for sql in (f"DELETE FROM share_views WHERE grant_id IN ({grants})",
                        f"DELETE FROM share_grants WHERE user_id IN ({ids})",
                        f"DELETE FROM credentials WHERE user_id IN ({ids})",
                        f"DELETE FROM interest_signals WHERE candidate_id IN ({ids})",
                        f"DELETE FROM applications WHERE candidate_id IN ({ids}) OR recruiter_id IN ({ids})",
                        f"DELETE FROM invitations WHERE candidate_id IN ({ids}) OR recruiter_id IN ({ids})",
                        f"DELETE FROM recruiter_reports WHERE reporter_id IN ({ids}) OR recruiter_id IN ({ids})",
                        f"DELETE FROM job_role_requirements WHERE recruiter_id IN ({ids})",
                        f"DELETE FROM screening_invites WHERE candidate_id IN ({ids}) OR recruiter_id IN ({ids})",
                        f"DELETE FROM user_progress WHERE user_id IN ({ids})",
                        f"DELETE FROM user_roadmaps WHERE user_id IN ({ids})",
                        f"DELETE FROM level_events WHERE user_id IN ({ids})",
                        f"DELETE FROM usage_events WHERE user_id IN ({ids})",
                        f"DELETE FROM admin_audit WHERE target_id IN ({ids})",
                        f"DELETE FROM users WHERE id IN ({ids})"):
                try:
                    db.session.execute(db.text(sql))
                    db.session.commit()
                except Exception as e:
                    db.session.rollback()
                    print("cleanup:", str(e)[:120])
    print(f"\n{sum(results)} of {len(results)} checks passed")
    sys.exit(0 if results and all(results) else 1)
