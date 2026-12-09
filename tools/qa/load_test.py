"""Several learners submit a speaking answer at the same moment: measures how long each waits and whether any fails
(Cloudflare cuts a request off after 100 s; Gemini may refuse calls over its per-minute limit).
Temporary accounts (@linguify.test) are created and removed afterwards, with their MongoDB sessions.

usage (from "Linguify new", with the system running):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\qa\\load_test.py [base url] [learners, default 4]
"""
import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv += [] if len(sys.argv) > 1 else ["http://127.0.0.1:8080"]
BASE = sys.argv[1].rstrip("/")
N = int(sys.argv[2]) if len(sys.argv) > 2 else 4
sys.argv = sys.argv[:2]  # e2e_test reads its base url from argv[1]

# reuse the end-to-end test's helpers without running it: import its top part only
src = open(os.path.join(HERE, "e2e_test.py"), encoding="utf-8").read().split("\ncreated = []")[0]
g = {"__file__": os.path.join(HERE, "e2e_test.py"), "__name__": "e2e_helpers"}
exec(compile(src, "e2e_test.py", "exec"), g)
make_user, speak, answer_for, app, db = g["make_user"], g["speak"], g["answer_for"], g["app"], g["db"]
AUDIO = g["AUDIO"]
LIMIT = 100  # seconds, Cloudflare

created, wavs = [], []
try:
    learners = []
    for i in range(N):
        g["TAG"] = f"load{i}{uuid.uuid4().hex[:4]}"
        uid, _, H = make_user("University Student", "IELTS")
        created.append(uid)
        r = requests.post(f"{BASE}/api/session/start", headers=H, json={"part": "part_1"}, timeout=180)
        r.raise_for_status()
        task = r.json()["task"]
        wav = f"load_{i}.wav"
        speak(answer_for(task), wav)
        wavs.append(os.path.join(AUDIO, wav))
        learners.append((i, H, r.json()["session_id"], wav))
        print(f"learner {i + 1}: ready", flush=True)

    def submit(item):
        i, H, sid, wav = item
        t = time.time()
        try:
            with open(os.path.join(AUDIO, wav), "rb") as f:
                r = requests.post(f"{BASE}/api/assessment/submit", headers=H, timeout=600,
                                  files={"audio": (wav, f, "audio/wav")}, data={"session_id": sid, "part": "part_1"})
            ok = r.status_code == 200 and (r.json().get("analysis") or {}).get("scored")
            note = r.status_code if not ok else (r.json().get("analysis") or {}).get("score")
        except Exception as e:
            ok, note = False, type(e).__name__
        return i, time.time() - t, ok, note

    print(f"\n{N} answers submitted at the same moment to {BASE} ...", flush=True)
    with ThreadPoolExecutor(max_workers=N) as pool:
        results = sorted(pool.map(submit, learners), key=lambda x: x[1])
    for i, secs, ok, note in results:
        flag = "OK " if ok and secs < LIMIT else ("SLOW" if ok else "FAIL")
        print(f"  [{flag}] learner {i + 1}: {secs:5.1f} s  ({note})")
    worst = max(s for _, s, _, _ in results)
    print(f"\nslowest {worst:.1f} s of {LIMIT} s allowed; "
          f"{sum(1 for r in results if r[2])} of {N} scored")
finally:
    for w in wavs:
        try:
            os.remove(w)
        except OSError:
            pass
    with app.app_context():
        ids = ",".join(f"'{i}'" for i in created)
        if ids:
            for sql in (f"DELETE FROM user_progress WHERE user_id IN ({ids})",
                        f"DELETE FROM user_roadmaps WHERE user_id IN ({ids})",
                        f"DELETE FROM level_events WHERE user_id IN ({ids})",
                        f"DELETE FROM usage_events WHERE user_id IN ({ids})",
                        f"DELETE FROM subscriptions WHERE user_id IN ({ids})",
                        f"DELETE FROM payments WHERE user_id IN ({ids})",
                        f"DELETE FROM users WHERE id IN ({ids})"):
                try:
                    db.session.execute(db.text(sql))
                except Exception as e:
                    print("cleanup:", e)
            db.session.commit()
    if created:  # MongoDB sessions: cleanup_mongo.py (orchestrator environment) reads last_test_users.json
        import json
        import subprocess
        with open(os.path.join(HERE, "last_test_users.json"), "w") as f:
            json.dump(created, f)
        root = os.path.dirname(os.path.dirname(HERE))
        py = os.path.join(root, "linguify-orchestrator-svc-main", ".venv", "Scripts", "python.exe")
        out = subprocess.run([py, os.path.join(HERE, "cleanup_mongo.py")], capture_output=True, text=True)
        print(f"temporary accounts removed ({len(created)}); {out.stdout.strip() or out.stderr.strip()[-200:]}")
