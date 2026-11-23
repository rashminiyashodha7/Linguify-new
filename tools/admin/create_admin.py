"""Creates (or resets the password of) a Linguify administrator. Admin accounts cannot be registered on the web.

usage (from "Linguify new"):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\admin\\create_admin.py admin@example.com "Full Name"
The password is asked for twice and never shown or stored in plain text.
"""
import getpass
import os
import sys

IDENTITY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-identity-svc--main")
sys.path.insert(0, os.path.abspath(IDENTITY))
os.chdir(IDENTITY)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(IDENTITY, ".env"))
from werkzeug.security import generate_password_hash  # noqa: E402
from app import create_app  # noqa: E402
from app.models import db, User  # noqa: E402

if len(sys.argv) < 2:
    sys.exit(__doc__)
email = sys.argv[1].strip().lower()
name = sys.argv[2] if len(sys.argv) > 2 else "Administrator"
password = os.getenv("LINGUIFY_ADMIN_PASSWORD") or getpass.getpass("New admin password (min. 12 characters): ")
if not os.getenv("LINGUIFY_ADMIN_PASSWORD") and password != getpass.getpass("Repeat the password: "):
    sys.exit("The passwords do not match.")
if len(password) < 12:
    sys.exit("Use at least 12 characters for an administrator password.")

app = create_app()
with app.app_context():
    user = User.query.filter_by(email=email).first()
    if user and user.role != 'Admin':
        sys.exit(f"{email} already belongs to a {user.role} account; use another address for the administrator.")
    if not user:
        user = User(email=email, role='Admin', pathway='CEFR', is_verified=True)
        db.session.add(user)
    user.password_hash = generate_password_hash(password)
    user.full_name = name
    user.status = 'active'
    db.session.commit()
    print(f"Administrator ready: {email}")
