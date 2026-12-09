# Linguify e-mail: who sends it and why

## The rule

Every e-mail comes from **one system identity, "Linguify"**: the platform's own mailbox. No message is ever
sent from a person's mailbox: not the developer's, an administrator's, a teacher's or a recruiter's.

| Message | From (what the reader sees) | Replies |
|---|---|---|
| Sign-up code, password reset, e-mail change, security notices | `Linguify <system mailbox>` | not expected (automatic message) |
| Account approved, results ready, recruiter requests | `Linguify <system mailbox>` | in the app |
| A teacher's class invitation | `Ms Perera via Linguify <system mailbox>` | the learner joins with the code in the app |
| "New message" / "Your teacher replied" | `Linguify <system mailbox>` | in the app: **Messages** |

Teachers and recruiters never type their own e-mail password into Linguify, and their addresses are never
shown to learners in e-mails.

## Why this is the professional and lawful way

1. **Transactional e-mail belongs to the service.** Codes, resets and alerts are sent by the data controller
   (the platform) about the user's account. Sri Lanka's Personal Data Protection Act No. 9 of 2022 (and the GDPR
   it follows) expects the controller to process the data, with security and **data minimisation**: a private
   person's mailbox has no place in that chain.
2. **Sending "as" a teacher is spoofing.** Gmail and other providers check SPF, DKIM and DMARC: mail that claims
   a teacher's address but leaves from Linguify's server fails those checks and is rejected or marked as spam.
   The accepted pattern is "*Teacher* via *Platform*" from the platform's address (Google Classroom, Microsoft
   Teams, Moodle do the same).
3. **Safeguarding minors.** School students are under 18. Keeping teacher-learner contact inside the platform
   keeps it visible, auditable (admin console > Activity, Classes > Messages) and lets an account be suspended;
   private e-mail contact would not.
4. **Phishing resistance.** Users learn one sender; a message from any other address asking for a code is
   suspicious. Every code e-mail says "Never share this code with anyone, including Linguify staff".
5. **Automatic-message headers.** `Auto-Submitted: auto-generated` (RFC 3834) stops out-of-office loops; the
   footer says why the message was sent and how to turn optional e-mails off (Settings > Notifications).

## Setting up the system mailbox (now)

1. Create a **new** Google account for the platform, e.g. `linguify.noreply@gmail.com` (any free name).
   Do not reuse the administrator's sign-in mailbox: whoever holds the app password can read that mailbox, and
   the administrator's own password-reset codes arrive there.
2. In that account: turn on **2-Step Verification**, then **App passwords** > create one for "Linguify".
3. Run, from the `Linguify new` folder:

   ```powershell
   powershell -ExecutionPolicy Bypass -File hosting\set_system_mail.ps1
   ```

   It asks for the address, the app password (hidden) and an optional support address, writes them into the
   identity and portal `.env` files and sends a test message.
4. Stop Linguify and start it again.

## In production

Use Linguify's own domain (e.g. `no-reply@linguify.lk`) through a transactional mail provider (Amazon SES,
Brevo, SendGrid...) with SPF, DKIM and DMARC records. Only the `.env` values change: the code is the same.
