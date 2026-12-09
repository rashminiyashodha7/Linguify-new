"""Public site endpoints.

  GET  /api/portal/site/config              the public web address (links for LinkedIn, CVs and e-mails)
  POST /api/portal/site/contact             the Contact page form {name, email, topic, organization, message}
  GET  /api/portal/admin/contact            administrators: the messages (newest first)
  POST /api/portal/admin/contact/<id>       administrators: {status: answered | closed | new}
"""
import ipaddress
import os
import re
import time
from datetime import datetime
from collections import defaultdict, deque
from urllib.parse import urlparse

from flask import Blueprint, jsonify, request

from app.models import ContactMessage, db
from app.utils.auth_check import require_roles

site_bp = Blueprint('site', __name__)
TOPICS = ('general', 'support', 'schools', 'recruiters', 'privacy', 'press')
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[A-Za-z]{2,}$")
_recent = defaultdict(deque)  # address -> times of recent contact messages (5 an hour)


def public_url():
    return os.getenv("PUBLIC_WEB_URL", "http://127.0.0.1:8080").rstrip("/")


def is_public(url):
    """LinkedIn and other sites accept only public web addresses: a real domain name, not localhost or a
    private network address such as 192.168.x.x."""
    host = (urlparse(url).hostname or "").lower()
    if not host or host == "localhost" or host.endswith((".local", ".localhost", ".test", ".internal")):
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        return "." in host


@site_bp.route('/api/portal/site/config', methods=['GET'])
def site_config():
    url = public_url()
    return jsonify({"public_url": url, "public": is_public(url), "https": url.startswith("https://")}), 200


@site_bp.route('/api/portal/site/contact', methods=['POST'])
def contact():
    data = request.get_json() or {}
    name = str(data.get("name") or "").strip()[:120]
    email = str(data.get("email") or "").strip()[:160]
    message = str(data.get("message") or "").strip()[:4000]
    topic = data.get("topic") if data.get("topic") in TOPICS else "general"
    if data.get("website"):  # hidden field: filled in only by robots
        return jsonify({"sent": True}), 201
    if not name or not EMAIL_RE.match(email) or len(message) < 10:
        return jsonify({"error": "Give your name, a valid e-mail address and a message of at least 10 characters."}), 400
    who = request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip()
    now, q = time.time(), _recent[who]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= 5:
        return jsonify({"error": "You have sent several messages in the last hour. Please try again later."}), 429
    q.append(now)
    db.session.add(ContactMessage(name=name, email=email, topic=topic, message=message,
                                  organization=str(data.get("organization") or "").strip()[:120] or None))
    db.session.commit()
    return jsonify({"sent": True}), 201


@site_bp.route('/api/portal/admin/contact', methods=['GET'])
@require_roles('Admin')
def admin_contact():
    rows = ContactMessage.query.order_by((ContactMessage.status != 'new'), ContactMessage.created_at.desc()).limit(300).all()
    return jsonify({"messages": [r.to_dict() for r in rows],
                    "new": ContactMessage.query.filter_by(status='new').count()}), 200


@site_bp.route('/api/portal/admin/contact/<msg_id>/reply', methods=['POST'])
@require_roles('Admin')
def admin_contact_reply(msg_id):
    """The administrator answers a contact message; it is e-mailed from Linguify's system mailbox and kept
    (encrypted) with the message, which is marked answered."""
    import requests as http
    from app.utils.auth_check import internal_headers
    row = ContactMessage.query.get(msg_id)
    if not row:
        return jsonify({"error": "Not found"}), 404
    text = str((request.get_json() or {}).get("message") or "").strip()[:4000]
    if len(text) < 2:
        return jsonify({"error": "Write a reply first."}), 400
    lines = [f"Dear {row.name},", *[p for p in text.splitlines() if p.strip()],
             "", "Kind regards,", "The Linguify team", "",
             f"Your message ({row.created_at.strftime('%d %b %Y') if row.created_at else ''}): "
             f"{(row.message or '')[:600]}"]
    try:
        res = http.post(f"{os.getenv('IDENTITY_SVC_URL', 'http://127.0.0.1:5001')}/api/auth/internal/mail",
                        headers=internal_headers(), timeout=40,
                        json={"to": row.email, "subject": "Re: your message to Linguify", "lines": lines,
                              "reason": "You wrote to Linguify through the Contact page."})
        sent = res.status_code == 200 and res.json().get("sent")
    except http.RequestException:
        sent = False
    if not sent:
        return jsonify({"error": "The e-mail could not be sent. Check the system mail settings and try again."}), 502
    row.reply, row.replied_at, row.status = text, datetime.utcnow(), "answered"
    row.replied_by = (request.user or {}).get("email") or (request.user or {}).get("user_id")
    db.session.commit()
    return jsonify({"message": row.to_dict(), "sent": True}), 200


@site_bp.route('/api/portal/admin/contact/<msg_id>', methods=['POST'])
@require_roles('Admin')
def admin_contact_status(msg_id):
    row = ContactMessage.query.get(msg_id)
    status = (request.get_json() or {}).get("status")
    if not row:
        return jsonify({"error": "Not found"}), 404
    if status not in ("new", "answered", "closed"):
        return jsonify({"error": "status must be new, answered or closed"}), 400
    row.status = status
    db.session.commit()
    return jsonify({"message": row.to_dict()}), 200
