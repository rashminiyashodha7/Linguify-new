"""Creates (setup) or removes (cleanup) temporary accounts of every role for the layout audit."""
import json
import os
import sys
import uuid
from datetime import datetime, timedelta

import requests

IDENTITY = r"C:\Linguify\Linguify new\linguify-identity-svc--main"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audit_users.json")
sys.path.insert(0, IDENTITY)
os.chdir(IDENTITY)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(IDENTITY, ".env"))
from app import create_app  # noqa: E402
from app.models import db, User  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

BASE = "http://127.0.0.1:8080"
app = create_app()

if sys.argv[1] == "cleanup":
    data = json.load(open(OUT))
    ids = ",".join(f"'{u['user']['id']}'" for u in data["users"].values())
    with app.app_context():
        for sql in (f"DELETE FROM user_progress WHERE user_id IN ({ids})", f"DELETE FROM user_roadmaps WHERE user_id IN ({ids})",
                    f"DELETE FROM login_events WHERE user_id IN ({ids})", f"DELETE FROM admin_audit WHERE target_id IN ({ids})",
                    f"DELETE FROM usage_events WHERE user_id IN ({ids})", f"DELETE FROM users WHERE id IN ({ids})"):
            db.session.execute(db.text(sql))
        db.session.commit()
    print("removed")
    sys.exit()

tag = uuid.uuid4().hex[:5]
roles = {"learner": "Working Professional", "teacher": "Teacher", "recruiter": "Recruiter", "admin": "Admin"}
out = {"users": {}}
with app.app_context():
    for k, role in roles.items():
        u = User(email=f"layout-{k}-{tag}@linguify.test", password_hash=generate_password_hash("Layout-Audit-2026"),
                 role=role, pathway="IELTS", is_verified=True, full_name=f"Anjali Wickramasinghe {k.title()}",
                 username=f"layout.{k}.{tag}", recruiter_visible=(k == "learner"), goal="Interview Preparation",
                 goal_set_at=datetime.utcnow())
        if k == "recruiter":
            u.org_name, u.org_website, u.org_registration = "Ceylon Customer Care (Pvt) Ltd", "https://ceylon-care.test", "PV 12345"
            u.org_verified_at = datetime.utcnow()
        db.session.add(u)
        db.session.commit()
        out["users"][k] = {"id": u.id, "email": u.email}
    lid = out["users"]["learner"]["id"]
    sids = []
    WP = {"part_1": ["interview"], "part_2": ["experience"], "part_3": ["information_exchange", "meetings"]}
    for d, track, sc in ((60, "general", 5.5), (45, "general", 6.0), (30, "general", 6.0), (20, "general", 6.5),
                         (12, "workplace", 6.0), (5, "general", 6.5), (2, "workplace", 6.5)):
        sid = str(uuid.uuid4())
        sids.append(sid)
        when = datetime.utcnow() - timedelta(days=d)
        for i in (1, 2, 3):
            coaching = {"segments": [{"text": "I ", "kind": "plain"}, {"text": "has went", "kind": "error", "correction": 0},
                                     {"text": " to the office early because the customers was waiting for a very long time and I wanted to help them.", "kind": "plain"}],
                        "corrections": [{"original": "has went", "corrected": "went", "type": "grammar", "explanation": "Past simple for a finished action."}],
                        "model_answer": "I went to the office early because customers were waiting, and I wanted to help them quickly.",
                        "vocabulary": [{"item": "resolve a complaint", "meaning": "solve a problem a customer has", "example": "I resolved the complaint the same day.", "situation": "Interviews"}],
                        "delivery": [{"name": "confidence", "status": "good", "evidence": {"speech_rate_wpm": 120, "pauses_per_minute": 4, "fillers_per_minute": 1}}]}
            db.session.execute(db.text(
                "INSERT INTO user_progress (id, user_id, session_id, part, score, pathway, weakness, timestamp, criteria, metrics, "
                "audit, needs_review, transcript, question, feedback, next_step, coaching) VALUES (:id, :u, :s, :p, :sc, 'IELTS', "
                "'Linking ideas with clear examples', :t, :c, :m, :a, 0, :tr, :q, :f, :n, :co)"),
                {"id": str(uuid.uuid4()), "u": lid, "s": sid, "p": f"part_{i}", "sc": sc + (i - 2) * 0.5,
                 "t": when + timedelta(minutes=5 * i),
                 "c": json.dumps({"fluency_coherence": sc, "lexical_resource": sc - 0.5, "grammar": sc}),
                 "m": json.dumps({"word_count": 140, "speech_rate_wpm": 118, "silent_pauses": 5, "filled_pauses": 3}),
                 "a": json.dumps({"track": track, "competencies": WP.get(f"part_{i}") if track == "workplace" else None}),
                 "tr": "I has went to the office early because the customers was waiting for a very long time and I wanted to help them.",
                 "q": "Tell me about a time you helped a customer.\nWhat did you learn from it?",
                 "f": "A clear answer with good examples; watch past tense forms.", "n": "Practise past simple in stories.",
                 "co": json.dumps(coaching)})
    db.session.commit()
for k, u in out["users"].items():
    r = requests.post(f"{BASE}/api/auth/login", json={"email": u["email"], "password": "Layout-Audit-2026"}).json()
    out["users"][k] = {"token": r["token"], "user": r["user"]}
out["session_id"] = sids[-2]
json.dump(out, open(OUT, "w"), indent=1)
print("ready", {k: v["user"]["role"] for k, v in out["users"].items()})
