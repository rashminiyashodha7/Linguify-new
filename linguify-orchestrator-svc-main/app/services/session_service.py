from pymongo import MongoClient
import os
import uuid
from datetime import datetime, timedelta

client = MongoClient(os.getenv("MONGO_URI"))
db = client.get_default_database()  # the database named in MONGO_URI

# an unfinished assessment can be continued for this long; later it must be started (and charged) again
SESSION_TTL = timedelta(hours=int(os.getenv("SESSION_TTL_HOURS", "3")))


def create_session(user_id, pathway, novel_task, part, gate_log=None, source="generated", track="general",
                   audience=None, screening_id=None):
    session_id = str(uuid.uuid4())
    session_data = {
        "session_id": session_id,
        "user_id": user_id,
        "pathway": pathway,
        "track": track,              # general | workplace
        "audience": audience,        # secondary | tertiary | workplace (learner category)
        "screening_id": screening_id,  # a recruiter's screening invitation, if any
        "part": part,              # Store which part they are practicing
        "status": "IN_PROGRESS",
        "created_at": datetime.utcnow(),
        "tasks": [{"part": part, "task": novel_task, "source": source, "gates": gate_log or []}]
    }
    db.sessions.insert_one(session_data)
    return session_id


def add_task(session_id, user_id, part, task, gate_log, source):
    """Fix (D08): later parts are appended to the same session document, with their gate results."""
    db.sessions.update_one(
        {"session_id": session_id, "user_id": user_id},
        {"$push": {"tasks": {"part": part, "task": task, "source": source, "gates": gate_log}},
         "$set": {"part": part}}
    )


def get_session(session_id, user_id=None):
    query = {"session_id": session_id}
    if user_id is not None:
        query["user_id"] = user_id
    return db.sessions.find_one(query, {"_id": 0})


def can_continue(session):
    """A session can take further parts only while it is open and recent (closes the free-assessment loophole)."""
    if not session or session.get("status") != "IN_PROGRESS":
        return False
    created = session.get("created_at") or datetime.utcnow()
    return datetime.utcnow() - created <= SESSION_TTL


def mark_completed(session_id):
    db.sessions.update_one({"session_id": session_id},
                           {"$set": {"status": "COMPLETED", "completed_at": datetime.utcnow()}})


def question_text(part, task):
    """The exact wording shown to the learner, kept on the server so the scorer never trusts the browser."""
    if part == "part_2":
        return " | ".join(x for x in [task.get("cue_card", ""), *task.get("bullets", []), task.get("closing", "")] if x)
    return " | ".join(task.get("questions", []))


def previous_tasks(user_id, part, limit=10):
    """The learner's recent tasks for one part (topics and question texts), newest first, so a new task can avoid
    repeating them (Experiment E1 found the same topic generated twice in 30 runs)."""
    if not user_id:
        return [], []
    topics, texts = [], []
    for s in db.sessions.find({"user_id": user_id}, {"tasks": 1}).sort("created_at", -1).limit(limit):
        for t in s.get("tasks", []):
            if isinstance(t, dict) and t.get("part") == part:
                task = t.get("task") or {}
                if task.get("topic"):
                    topics.append(task["topic"])
                if part == "part_2":
                    texts.append(" ".join([task.get("cue_card", "")] + list(task.get("bullets", []))))
                else:
                    texts.extend(task.get("questions", []))
    return list(dict.fromkeys(topics)), texts


def save_question_item(item):
    """Every generated (or fallback) task with its gate results and Stage B score, for audit and for expert
    review (thesis Table 18, question_items). Contains no learner data."""
    item = {"item_id": str(uuid.uuid4()), "created_at": datetime.utcnow(), "expert": None, **item}
    db.question_items.insert_one(item)
    return item["item_id"]


def latest_task(session, part):
    tasks = [t for t in session.get("tasks", []) if t.get("part") == part]
    return tasks[-1] if tasks else None
