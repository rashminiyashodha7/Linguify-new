"""System e-mail: every message Linguify sends comes from one system identity, never from a person's mailbox.

    From:      "Linguify" <MAIL_FROM_ADDRESS>     (the platform's own sending mailbox)
    Reply-To:  MAIL_REPLY_TO                      (optional support address; otherwise replies are not expected)
    Headers:   Auto-Submitted: auto-generated     (RFC 3834: no auto-replies or out-of-office loops)

Why: e-mails about an account (codes, password resets, approvals) are transactional messages of the service, so
they come from the service (Sri Lanka PDPA No. 9 of 2022: the controller sends them; a personal address would
expose a private person's mailbox and be indistinguishable from phishing). With Gmail SMTP the From address must
be the signed-in account (MAIL_USERNAME) or one of its verified "Send mail as" aliases; in production the address
is on Linguify's own domain with SPF, DKIM and DMARC (see hosting/EMAIL.md).

Without MAIL_USERNAME / MAIL_PASSWORD the message is printed instead (development).
"""
import html as _html
import os

from flask import current_app
from flask_mail import Message

BRAND = "#4338ca"


def sender():
    """(display name, address) of the system mailbox."""
    name = os.getenv("MAIL_FROM_NAME", "Linguify").strip() or "Linguify"
    address = (os.getenv("MAIL_FROM_ADDRESS") or os.getenv("MAIL_USERNAME") or "").strip()
    return name, address


def configured():
    return bool(current_app.config.get('MAIL_USERNAME') and current_app.config.get('MAIL_PASSWORD'))


def render(lines, button=None, code=None, reason=None):
    """Linguify's e-mail layout: a heading bar, paragraphs, an optional one-time code and button, and a footer
    that says why the message was sent and that it is automatic."""
    esc = _html.escape
    body = "".join(f"<p style='margin:0 0 12px;line-height:1.6'>{esc(str(x))}</p>" for x in lines)
    if code:
        body += (f"<div style='margin:18px 0;padding:16px;border-radius:12px;background:#eef2ff;text-align:center'>"
                 f"<div style='font-size:12px;color:#475569;letter-spacing:.08em;text-transform:uppercase'>Your code</div>"
                 f"<div style='font-size:32px;font-weight:800;letter-spacing:8px;color:#0f172a;font-family:Consolas,monospace'>"
                 f"{esc(code)}</div></div>")
    if button:
        body += (f"<p style='margin:20px 0'><a href='{esc(button[1])}' style='display:inline-block;background:{BRAND};"
                 f"color:#fff;padding:11px 20px;border-radius:10px;text-decoration:none;font-weight:600'>"
                 f"{esc(button[0])}</a></p>")
    footer = esc(reason or "You receive this because of your Linguify account. Change your e-mail preferences "
                           "under Settings.")
    return (f"<div style='background:#f1f5f9;padding:24px 12px'>"
            f"<div style='font-family:Inter,Segoe UI,Arial,sans-serif;max-width:560px;margin:auto;background:#fff;"
            f"border-radius:16px;overflow:hidden;color:#0f172a;border:1px solid #e2e8f0'>"
            f"<div style='background:{BRAND};color:#fff;padding:16px 24px;font-size:20px;font-weight:800'>Linguify</div>"
            f"<div style='padding:24px'>{body}</div>"
            f"<div style='padding:14px 24px;background:#f8fafc;font-size:12px;color:#64748b;line-height:1.5'>{footer}<br>"
            f"This is an automatic message from the Linguify platform. Please do not reply to it; use Messages "
            f"inside Linguify instead.</div></div></div>")


def plain(lines, button=None, code=None):
    text = "\n\n".join(str(x) for x in lines)
    if code:
        text += f"\n\nYour code: {code}"
    if button:
        text += f"\n\n{button[0]}: {button[1]}"
    return text + "\n\n-- \nLinguify (automatic message, please do not reply)"


def send(to, subject, lines, button=None, code=None, reason=None, raise_errors=False):
    """Sends one message from the system identity. Returns True when it was handed to the mail server."""
    domain = str(to or "").rsplit("@", 1)[-1].strip().lower()
    if domain.endswith((".test", ".example", ".invalid", ".localhost")) or domain in ("example.com", "example.net", "example.org"):
        # RFC 2606 / 6761 reserved names (test accounts) never receive mail
        print(f"[MAIL SKIPPED] reserved test domain: {to}: {subject}{' | code ' + code if code else ''}")
        return True
    if not configured():
        print(f"[MAIL MOCK] to {to}: {subject} | {' '.join(str(x) for x in lines)}{' | code ' + code if code else ''}")
        return False
    name, address = sender()
    msg = Message(subject=subject, recipients=[to], sender=(name, address),
                  html=render(lines, button, code, reason), body=plain(lines, button, code),
                  reply_to=os.getenv("MAIL_REPLY_TO") or None,
                  extra_headers={"Auto-Submitted": "auto-generated", "X-Auto-Response-Suppress": "All"})
    try:
        current_app.mail.send(msg)
        return True
    except Exception as e:  # noqa: BLE001  the caller decides whether a failed e-mail stops the action
        print(f"[mail] {subject} to {to} failed: {e}")
        if raise_errors:
            raise
        return False
