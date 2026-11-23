"""Demo accounts and data for presentations (viva, supervisor demos). Adds a learner with four weeks of history,
a school student, a teacher with a class, a recruiter and a pending recruiter; "clean" removes all of it again.
No administrator is created: make your own with tools\\admin\\create_admin.py.

usage (from "Linguify new"):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\demo\\demo_data.py seed     (asks for a demo password)
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\demo\\demo_data.py clean
"""
import getpass
import json, os, sys, uuid, datetime
ROOT = r"C:\Linguify\Linguify new"
IDENTITY = os.path.join(ROOT, "linguify-identity-svc--main")
sys.path.insert(0, IDENTITY); os.chdir(IDENTITY)
from dotenv import load_dotenv
load_dotenv(os.path.join(IDENTITY, ".env"))
from app import create_app
from app.models import db, User, ClassEnrollment
from app.routes.auth_routes import _token_for
from werkzeug.security import generate_password_hash

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_accounts.json")
app = create_app()
PASSWORD = None if sys.argv[1:] == ["clean"] else (os.getenv("LINGUIFY_DEMO_PASSWORD") or getpass.getpass("Password for the demo accounts: "))

def user(email, role, pathway, name, status="active", country="Sri Lanka", lang="en", visible=False):
    u = User(email=email, password_hash=generate_password_hash(PASSWORD), role=role, pathway=pathway,
             is_verified=True, status=status, full_name=name, country=country, ui_language=lang, recruiter_visible=visible)
    db.session.add(u); db.session.flush(); return u

with app.app_context():
    if sys.argv[1] == "clean":
        ids = json.load(open(OUT))["ids"]
        q = ",".join(f"'{i}'" for i in ids)
        for sql in (f"DELETE FROM class_enrollments WHERE user_id IN ({q})", f"DELETE FROM user_progress WHERE user_id IN ({q})",
                    f"DELETE FROM user_roadmaps WHERE user_id IN ({q})", f"DELETE FROM teacher_inquiries WHERE teacher_id IN ({q})",
                    f"DELETE FROM classrooms WHERE teacher_id IN ({q})", f"DELETE FROM usage_events WHERE user_id IN ({q})",
                    f"DELETE FROM subscriptions WHERE user_id IN ({q})", f"DELETE FROM payments WHERE user_id IN ({q})",
                    f"DELETE FROM job_role_requirements WHERE recruiter_id IN ({q})", f"DELETE FROM users WHERE id IN ({q})"):
            db.session.execute(db.text(sql))
        db.session.commit(); print("cleaned", len(ids)); sys.exit()

    tag = uuid.uuid4().hex[:5]
    L = user(f"demo-nimali-{tag}@linguify.test", "University Student", "IELTS", "Nimali Perera", visible=True)
    S = user(f"demo-kavin-{tag}@linguify.test", "School Student", "CEFR", "Kavin Raj", lang="ta")
    T = user(f"demo-teacher-{tag}@linguify.test", "Teacher", "CEFR", "Dilani Fernando")
    P = user(f"demo-pending-{tag}@linguify.test", "Recruiter", "CEFR", "Ahmed Rizvi", status="pending", country="Maldives")
    R = user(f"demo-recruiter-{tag}@linguify.test", "Recruiter", "CEFR", "Sarah Jayasinghe")
    db.session.commit()
    code = "DEMO" + tag[:2].upper()
    db.session.execute(db.text("INSERT INTO classrooms (id, teacher_id, class_name, class_code, description, created_at) "
                               "VALUES (:i,:t,'Grade 12 Spoken English',:c,'Spoken English practice group',NOW())"),
                       {"i": str(uuid.uuid4()), "t": T.id, "c": code})
    for u in (L, S):
        db.session.add(ClassEnrollment(user_id=u.id, class_code=code))
    db.session.execute(db.text("INSERT INTO teacher_inquiries (id, teacher_id, student_email, class_code, subject, message, created_at) "
                               "VALUES (:i,:t,:e,:c,'Part 2 timing','How can I use the one minute of preparation better?',NOW())"),
                       {"i": str(uuid.uuid4()), "t": T.id, "e": L.email, "c": code})
    # learner history: four assessments over three weeks, criteria improving
    now = datetime.datetime.utcnow()
    hist = [(21, 4.5, (4.5, 4.5, 4.5)), (14, 5.0, (5.0, 5.5, 4.5)), (7, 5.5, (5.5, 6.0, 5.0)), (1, 6.0, (6.0, 6.5, 5.5))]
    for days, score, (fc, lr, gr) in hist:
        sid = str(uuid.uuid4())
        for i, part in enumerate(("part_1", "part_2", "part_3")):
            flagged = days == 1 and part == "part_3"
            db.session.execute(db.text(
                "INSERT INTO user_progress (id,user_id,session_id,part,score,pathway,weakness,timestamp,criteria,metrics,question,transcript,feedback,next_step,flags,audit,score_spread,needs_review) "
                "VALUES (:id,:u,:s,:p,:sc,'IELTS',:w,:ts,:cr,:m,:q,:tr,:fb,:ns,:fl,:au,:sp,:nr)"),
                {"id": str(uuid.uuid4()), "u": L.id, "s": sid, "p": part, "sc": score, "ts": now - datetime.timedelta(days=days, minutes=10 - i),
                 "w": ["Linking ideas in longer answers", "Range of vocabulary", "Complex sentences"][i],
                 "cr": json.dumps({"fluency_coherence": fc, "lexical_resource": lr, "grammar": gr, "pronunciation": "not assessed"}),
                 "m": json.dumps({"word_count": 180 + days, "speech_rate_wpm": 112.4, "silent_pauses": 9, "filled_pauses": 4, "mtld": 58.2}),
                 "q": "Describe a place in your hometown that you like. | where it is | what you do there | and explain why you like it",
                 "tr": "Um, I would like to talk about the lake in Kandy. It is in the middle of the city and I go there with my friends in the evening because it is very quiet and beautiful.",
                 "fb": "You described the place clearly, for example \"I go there with my friends in the evening\". Try to add more detail and fewer pauses.",
                 "ns": "Record a two-minute talk about a festival, using three linking words.",
                 "fl": json.dumps(["scorer_disagreement"] if flagged else []),
                 "au": json.dumps({"model": "gemini-2.5-flash", "prompt_version": "assess-2026.11", "asr_model": "whisper-base"}),
                 "sp": 1.5 if flagged else 0.17, "nr": flagged})
    db.session.execute(db.text("INSERT INTO user_roadmaps (id,user_id,tasks_json,updated_at) VALUES (:i,:u,:t,NOW())"),
                       {"i": str(uuid.uuid4()), "u": L.id, "t": json.dumps([
                           "Day 1: Record a 2-minute talk about your hometown using 'because', 'so' and 'however'.",
                           "Day 2: Learn ten topic words about travel and use each in a spoken sentence.",
                           "Day 3: Answer four Part 1 questions, adding one reason to every answer.",
                           "Day 4: Practise Part 3: give an opinion, a reason and an example for two questions.",
                           "Day 5: Take a full practice assessment and compare your fluency score."])})
    db.session.commit()
    out = {"ids": [L.id, S.id, T.id, P.id, R.id], "code": code,
           "learner": {"token": _token_for(L), "user": L.to_dict()}, "teacher": {"token": _token_for(T), "user": T.to_dict()},
           "recruiter": {"token": _token_for(R), "user": R.to_dict()},
           "school": {"token": _token_for(S), "user": S.to_dict()}}
    json.dump(out, open(OUT, "w"))
    print("Demo data ready. Class code:", code)
    for k in ("learner", "school", "teacher", "recruiter"):
        print(f"  {k:10} {out[k]['user']['email']}")
    print("  pending    " + P.email + "  (approve it in the admin console)")
