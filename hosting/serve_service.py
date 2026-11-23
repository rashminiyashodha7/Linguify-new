"""Runs one Linguify service on the Waitress production server instead of Flask's debug server.

usage: <service>\\.venv\\Scripts\\python.exe serve_service.py <service folder> <port>
The service's own run.py builds the app (and configures Gemini) exactly as in development.
"""
import importlib
import os
import sys

folder, port = os.path.abspath(sys.argv[1]), int(sys.argv[2])
os.chdir(folder)  # .env, uploads and outbox paths are relative to the service folder
sys.path.insert(0, folder)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(folder, ".env"))
run = importlib.import_module("run")
app = getattr(run, "app", None)  # assessment, learning and portal build the app (and configure Gemini) in run.py
if app is None:  # identity and orchestrator: the application factory in the app package
    app = importlib.import_module("app").create_app()
app.debug = False

from waitress import serve  # noqa: E402

print(f"{os.path.basename(folder)} on http://127.0.0.1:{port}", flush=True)
serve(app, host="127.0.0.1", port=port, threads=8, max_request_body_size=50 * 1024 * 1024)
