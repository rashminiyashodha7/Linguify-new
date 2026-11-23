"""Removes the MongoDB sessions of the temporary accounts made by e2e_test.py.
usage: linguify-orchestrator-svc-main\\.venv\\Scripts\\python.exe tools\\qa\\cleanup_mongo.py"""
import json
import os

from dotenv import load_dotenv
from pymongo import MongoClient

HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(HERE, "..", "..", "linguify-orchestrator-svc-main", ".env"))
ids = json.load(open(os.path.join(HERE, "last_test_users.json")))
db = MongoClient(os.getenv("MONGO_URI")).get_default_database()
print("removed sessions:", db.sessions.delete_many({"user_id": {"$in": ids}}).deleted_count)
