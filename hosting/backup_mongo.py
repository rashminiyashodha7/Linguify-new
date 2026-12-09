"""Exports every collection of the orchestrator's MongoDB database to JSON files (one per collection).

usage: <orchestrator>\\.venv\\Scripts\\python.exe backup_mongo.py <output folder>
Reads MONGO_URI from linguify-orchestrator-svc-main\\.env. Extended JSON keeps ObjectIds and dates restorable.
"""
import os
import sys

from bson import json_util
from dotenv import dotenv_values
from pymongo import MongoClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
uri = dotenv_values(os.path.join(ROOT, "linguify-orchestrator-svc-main", ".env")).get("MONGO_URI")
if not uri or len(sys.argv) < 2:
    sys.exit(__doc__)
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
client = MongoClient(uri, serverSelectionTimeoutMS=5000)
db = client.get_default_database()
for name in db.list_collection_names():
    docs = list(db[name].find())
    with open(os.path.join(out, f"{name}.json"), "w", encoding="utf-8") as f:
        f.write(json_util.dumps(docs, json_options=json_util.RELAXED_JSON_OPTIONS))
    print(f"mongo {name}: {len(docs)} documents")
