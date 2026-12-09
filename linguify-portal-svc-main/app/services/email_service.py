"""E-mail from the portal (class invitations, message alerts), always from Linguify's system mailbox.

A teacher's invitation is sent *by Linguify on behalf of* the teacher: the From name is "<Teacher> via Linguify"
and the address is the platform's own (the pattern of Google Classroom and Microsoft Teams). The teacher's personal
address is never used to send and never shown, and learners answer inside Linguify (Messages), not by e-mail:
- Gmail and other providers reject or flag mail whose From domain is not the sending server's (SPF/DKIM/DMARC),
  so sending "as" a teacher's own address would be spoofing;
- school students are minors: keeping teacher-learner contact inside the platform keeps it visible to the
  school and auditable (safeguarding), and nobody's private e-mail address is passed on (PDPA No. 9 of 2022,
  data minimisation).

Settings (.env of this service): SMTP_SERVER, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD (or SENDER_PASSWORD),
SENDER_EMAIL (the From address; defaults to SMTP_USERNAME), MAIL_FROM_NAME (default "Linguify"), MAIL_REPLY_TO
(optional support address), PUBLIC_WEB_URL (links in the message).
"""
import html
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, make_msgid

BRAND = "#4338ca"


def _web(path=""):
    return os.getenv("PUBLIC_WEB_URL", "http://127.0.0.1:8080").rstrip("/") + path


def _layout(title, paragraphs_html, button=None, reason=""):
    btn = ""
    if button:
        btn = (f"<p style='margin:22px 0'><a href='{html.escape(button[1])}' style='display:inline-block;"
               f"background:{BRAND};color:#fff;padding:11px 20px;border-radius:10px;text-decoration:none;"
               f"font-weight:600'>{html.escape(button[0])}</a></p>")
    return (f"<div style='background:#f1f5f9;padding:24px 12px'>"
            f"<div style='font-family:Inter,Segoe UI,Arial,sans-serif;max-width:560px;margin:auto;background:#fff;"
            f"border-radius:16px;overflow:hidden;color:#0f172a;border:1px solid #e2e8f0'>"
            f"<div style='background:{BRAND};color:#fff;padding:16px 24px;font-size:20px;font-weight:800'>Linguify</div>"
            f"<div style='padding:24px;line-height:1.6'><h2 style='margin:0 0 14px;font-size:20px'>{html.escape(title)}</h2>"
            f"{paragraphs_html}{btn}</div>"
            f"<div style='padding:14px 24px;background:#f8fafc;font-size:12px;color:#64748b;line-height:1.5'>"
            f"{html.escape(reason)}<br>This is an automatic message from the Linguify platform. Please do not reply "
            f"to it; use Messages inside Linguify instead.</div></div></div>")


# RFC 2606 / RFC 6761 reserved names never receive mail: test accounts use them, and sending would only bounce
RESERVED_TLDS = (".test", ".example", ".invalid", ".localhost")
RESERVED_DOMAINS = ("example.com", "example.net", "example.org")


def reserved_address(address):
    domain = str(address or "").rsplit("@", 1)[-1].strip().lower()
    return domain.endswith(RESERVED_TLDS) or domain in RESERVED_DOMAINS


class EmailService:
    def __init__(self):
        self.smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", 587))
        self.login = os.getenv("SMTP_USERNAME") or os.getenv("SENDER_EMAIL") or ""
        self.sender_email = os.getenv("SENDER_EMAIL") or self.login or "noreply@linguify.local"
        self.sender_password = os.getenv("SMTP_PASSWORD") or os.getenv("SENDER_PASSWORD") or ""
        self.sender_name = os.getenv("MAIL_FROM_NAME", "Linguify").strip() or "Linguify"
        self.reply_to = os.getenv("MAIL_REPLY_TO") or None

    def _send(self, to, subject, body_html, text, display_name=None):
        if reserved_address(to):
            print(f"[MAIL SKIPPED] reserved test domain: {to} | {subject}")
            return True
        if not self.sender_password:
            print(f"[MAIL MOCK] to {to} | {subject}")
            return True
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = formataddr((display_name or self.sender_name, self.sender_email))
        msg["To"] = to
        msg["Message-ID"] = make_msgid(domain=self.sender_email.split("@")[-1] or None)
        msg["Auto-Submitted"] = "auto-generated"
        msg["X-Auto-Response-Suppress"] = "All"
        if self.reply_to:
            msg["Reply-To"] = self.reply_to
        msg.attach(MIMEText(text, "plain", "utf-8"))
        msg.attach(MIMEText(body_html, "html", "utf-8"))
        try:
            with smtplib.SMTP(self.smtp_server, self.smtp_port, timeout=30) as server:
                server.starttls()
                server.login(self.login or self.sender_email, self.sender_password)
                server.sendmail(self.sender_email, [to], msg.as_string())
            return True
        except Exception as e:  # noqa: BLE001  an e-mail never blocks the action that caused it
            print(f"[mail] {subject} to {to} failed: {e}")
            return False

    def send_teacher_inquiry(self, teacher_email, student_name, class_name, subject, message_body):
        """Tells a teacher about a new learner message. The text is shown, but the answer is given in Linguify."""
        e = html.escape
        body = (f"<p><strong>{e(student_name)}</strong> sent you a message in <strong>{e(class_name)}</strong>.</p>"
                f"<p style='margin:0 0 6px;color:#475569'>Subject: <strong>{e(subject)}</strong></p>"
                f"<div style='background:#f4f6f8;padding:14px;border-radius:10px;white-space:pre-wrap'>"
                f"{e(message_body[:1500])}</div>")
        text = f"{student_name} sent you a message in {class_name}.\nSubject: {subject}\n\n{message_body[:1500]}\n\n" \
               f"Reply in Linguify: {_web('/portal?tab=messages')}"
        return self._send(teacher_email, f"New message from {student_name} ({class_name})",
                          _layout("New message from a learner", body, ("Reply in Linguify", _web("/portal?tab=messages")),
                                  "You receive this because you teach this class on Linguify. Turn these e-mails off "
                                  "under Settings > Notifications."), text)

    def send_inquiry_reply(self, student_email, class_name, subject, reply_body, teacher_name="Your teacher"):
        e = html.escape
        body = (f"<p><strong>{e(teacher_name)}</strong> replied in <strong>{e(class_name)}</strong> "
                f"(subject: {e(subject)}).</p>"
                f"<div style='background:#f4f6f8;padding:14px;border-radius:10px;white-space:pre-wrap'>"
                f"{e(reply_body[:1500])}</div>")
        text = f"{teacher_name} replied in {class_name} ({subject}):\n\n{reply_body[:1500]}\n\n" \
               f"Open the conversation: {_web('/classes')}"
        return self._send(student_email, f"{teacher_name} replied: {subject}",
                          _layout("Your teacher replied", body, ("Open the conversation", _web("/classes")),
                                  "You receive this because you are a member of this class on Linguify. Turn these "
                                  "e-mails off under Settings > Notifications."), text)

    def send_class_invitation(self, student_email, class_code, class_name, teacher_name, institution=None):
        """A class invitation, sent by Linguify on behalf of the teacher ("<Teacher> via Linguify")."""
        e = html.escape
        who = f"{teacher_name}" + (f" ({institution})" if institution else "")
        body = (f"<p>Hello,</p><p><strong>{e(who)}</strong> invited you to join the class "
                f"<strong>{e(class_name)}</strong> on Linguify, the spoken-English practice platform.</p>"
                f"<div style='background:#eef2ff;padding:16px;border-radius:12px;text-align:center;margin:18px 0'>"
                f"<div style='font-size:12px;color:#475569;letter-spacing:.08em'>CLASS CODE</div>"
                f"<div style='font-size:30px;font-weight:800;letter-spacing:6px;font-family:Consolas,monospace'>"
                f"{e(class_code)}</div></div>"
                f"<ol style='padding-left:18px'><li>Sign in to Linguify (or create a free learner account).</li>"
                f"<li>Open <strong>My classes</strong> and choose <strong>Join a class</strong>.</li>"
                f"<li>Enter the code <strong>{e(class_code)}</strong>.</li></ol>"
                f"<p style='color:#475569;font-size:14px'>When you join, your teacher can see your speaking results "
                f"for this class. You can leave the class at any time.</p>")
        text = (f"{who} invited you to join the class {class_name} on Linguify.\n\nClass code: {class_code}\n"
                f"Sign in, open My classes, choose Join a class and enter the code.\n{_web('/classes')}")
        return self._send(student_email, f"{teacher_name} invited you to {class_name} on Linguify",
                          _layout("You are invited to a class", body, ("Open Linguify", _web(f"/classes?join={class_code}")),
                                  "You receive this because a teacher entered your e-mail address to invite you. If "
                                  "you did not expect it, ignore this e-mail: nothing happens unless you join."),
                          text, display_name=f"{teacher_name} via Linguify")
