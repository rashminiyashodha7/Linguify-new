"""Sends one test message through the identity service's mail settings and shows who it comes from.

usage (from "Linguify new"):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\admin\\mail_test.py you@example.com
"""
import os
import sys

IDENTITY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-identity-svc--main")
sys.path.insert(0, os.path.abspath(IDENTITY))
os.chdir(IDENTITY)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(IDENTITY, ".env"), override=True)
from app import create_app  # noqa: E402
from app.services import mailer  # noqa: E402

if len(sys.argv) < 2:
    sys.exit(__doc__)
app = create_app()
with app.app_context():
    name, address = mailer.sender()
    print(f"From: {name} <{address}>   Reply-To: {os.getenv('MAIL_REPLY_TO') or '(none)'}")
    ok = mailer.send(sys.argv[1], "Linguify test message",
                     ["This is a test of Linguify's system e-mail.",
                      "If you can read this, codes, password resets and notifications will arrive from this address."],
                     reason="You receive this because an administrator ran the mail test.", raise_errors=True)
    print("sent" if ok else "not sent (mail settings are missing; the message was printed above)")
