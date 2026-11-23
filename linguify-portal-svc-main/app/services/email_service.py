import html
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os

class EmailService:
    def __init__(self):
        self.smtp_server = os.getenv("SMTP_SERVER", "smtp.office365.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", 587))
        # FIX: Check SENDER_EMAIL or SMTP_USERNAME instead of non-existent SMTP_EMAIL
        self.sender_email = os.getenv("SENDER_EMAIL") or os.getenv("SMTP_USERNAME") or "noreply@linguify.ai"
        self.sender_password = os.getenv("SENDER_PASSWORD") or os.getenv("SMTP_PASSWORD") or ""

    def send_teacher_inquiry(self, teacher_email, student_email, class_name, subject, message_body):
        """Sends a student's inquiry email to the instructor."""
        if not self.sender_password:
            print(f"[MAIL MOCK] Inquiry from {student_email} to {teacher_email} | Subject: {subject}")
            return True

        email_subject = f"[Linguify Inquiry] Message from student in {class_name}: {subject}"
        # learner text is escaped so it cannot inject markup or links into the e-mail
        class_name, subject, message_body = (html.escape(str(x)) for x in (class_name, subject, message_body))

        body = f"""
        <html>
            <body style="font-family: Arial, sans-serif; color: #333; line-height: 1.6;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #e0e0e0; border-radius: 8px;">
                    <h2 style="color: #4A90E2;">New Student Message</h2>
                    <p>You have received a message from a student in your class <strong>{class_name}</strong>.</p>
                    <p><strong>Student Email:</strong> {student_email}</p>
                    <p><strong>Subject:</strong> {subject}</p>
                    
                    <div style="background-color: #f4f6f8; padding: 15px; border-radius: 6px; margin: 20px 0;">
                        <p style="margin: 0; white-space: pre-wrap;">{message_body}</p>
                    </div>

                    <p style="font-size: 12px; color: #888;">You can reply directly to the student at {student_email}.</p>
                </div>
            </body>
        </html>
        """

        msg = MIMEMultipart("alternative")
        msg["Subject"] = email_subject
        msg["From"] = self.sender_email
        msg["To"] = teacher_email
        msg.attach(MIMEText(body, "html"))

        try:
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.sendmail(self.sender_email, teacher_email, msg.as_string())
            return True
        except Exception as e:
            print(f"Failed to send inquiry email: {str(e)}")
            return False

    def send_inquiry_reply(self, student_email, class_name, subject, reply_body):
        """Sends a teacher's reply to the student who asked."""
        if not self.sender_password:
            print(f"[MAIL MOCK] Reply to {student_email} | Subject: Re: {subject}")
            return True
        class_name, subject_html, reply_html = (html.escape(str(x)) for x in (class_name, subject, reply_body))
        body = f"""
        <html><body style="font-family: Arial, sans-serif; color: #333; line-height: 1.6;">
          <div style="max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #e0e0e0; border-radius: 8px;">
            <h2 style="color: #4A90E2;">Your teacher replied</h2>
            <p>Class: <strong>{class_name}</strong> &middot; Subject: <strong>{subject_html}</strong></p>
            <div style="background-color: #f4f6f8; padding: 15px; border-radius: 6px; margin: 20px 0;">
              <p style="margin: 0; white-space: pre-wrap;">{reply_html}</p>
            </div>
          </div>
        </body></html>
        """
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"[Linguify] Re: {subject}"
        msg["From"] = self.sender_email
        msg["To"] = student_email
        msg.attach(MIMEText(body, "html"))
        try:
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.sendmail(self.sender_email, student_email, msg.as_string())
            return True
        except Exception as e:
            print(f"Failed to send reply email: {str(e)}")
            return False

    def send_class_invitation(self, student_email, class_code, class_name, teacher_name):
        """
        Sends an email invitation to a student containing the classroom code.
        """
        if not self.sender_password:
            print(f"[MAIL MOCK] SMTP Password not set. Skipping real send. Invite Code for {student_email}: {class_code}")
            return True

        subject = f"You've been invited to join {class_name} on Linguify!"
        
        body = f"""
        <html>
            <body style="font-family: Arial, sans-serif; color: #333; line-height: 1.6;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #e0e0e0; border-radius: 8px;">
                    <h2 style="color: #4A90E2;">Linguify Classroom Invitation</h2>
                    <p>Hello,</p>
                    <p>Your instructor, <strong>{teacher_name}</strong>, has invited you to join the classroom <strong>"{class_name}"</strong> on Linguify.</p>
                    
                    <div style="background-color: #f4f6f8; padding: 15px; border-radius: 6px; text-align: center; margin: 20px 0;">
                        <span style="font-size: 14px; color: #666; display: block; margin-bottom: 5px;">YOUR CLASS JOIN CODE</span>
                        <span style="font-size: 28px; font-weight: bold; letter-spacing: 4px; color: #111827;">{class_code}</span>
                    </div>

                    <p>To accept this invitation:</p>
                    <ol>
                        <li>Log in to your <strong>Linguify Student Account</strong>.</li>
                        <li>Navigate to <strong>Join Class</strong>.</li>
                        <li>Enter the code: <strong>{class_code}</strong></li>
                    </ol>

                    <p style="margin-top: 30px; font-size: 12px; color: #888;">If you did not expect this invitation, you can safely ignore this email.</p>
                </div>
            </body>
        </html>
        """

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = self.sender_email
        msg["To"] = student_email
        msg.attach(MIMEText(body, "html"))

        try:
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.sendmail(self.sender_email, student_email, msg.as_string())
            print(f"Invitation email successfully sent to {student_email}")
            return True
        except Exception as e:
            print(f"Failed to send email to {student_email}: {str(e)}")
            return False