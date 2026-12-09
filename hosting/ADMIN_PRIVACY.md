# Administrator access and learner privacy

This note says what a Linguify administrator can and cannot see, and why. It applies to the admin console (`/admin`) and to the portal service's `/api/portal/admin/*` endpoints.

## Principles

The design follows four principles:

- **Purpose limitation and data minimisation.** These come from Sri Lanka's Personal Data Protection Act No. 9 of 2022 (sections on processing and minimisation) and GDPR Article 5(1)(b)–(c). An administrator runs the service: accounts, approvals, plans, payments, classes and safety. None of that needs a learner's answers or scores, so the console does not show them.
- **Privacy by design and by default** (GDPR Article 25). Private content is hidden by default. It becomes visible only through a specific, recorded action.
- **Security of processing** (GDPR Article 32). Private text and files are encrypted at rest, and access is logged.
- **Least privilege.** A learner's results are seen only by:
  - the learner;
  - the teacher of a class the learner chooses to send a report to;
  - recruiters, and only when the learner switches sharing on (adults only).

## What the administrator sees

| Area | Administrator sees | Administrator does not see |
|---|---|---|
| **Learners** | Account details; number of assessments, answers recorded, first and latest assessment dates; sessions (date, track, number of parts, status) | Scores, levels, criteria, transcripts, answers, feedback, reports, review requests' contents |
| **Classes** | Classes, teachers, enrolment counts; for each learner, number of assessments and answers waiting for teacher review | Learners' levels and scores |
| **Messages** | Who wrote in which class, when, how many messages, answered or not | Message text, unless a participant reports a message (below) |
| **Teacher review** | Counts only (waiting, reviewed) on the Quality tab | The review queue. Reviewing AI scores is a teacher's task, for learners who send them a report |
| **Contact page** | Messages sent to Linguify through the Contact page (they are addressed to the administrators) | — |
| **Recruiters / teachers** | Organization or institution details submitted for verification | — |

There is no administrator endpoint that returns scores, transcripts or reports. The earlier review-queue endpoints were removed.

## Reported messages (safeguarding)

Learners can be under 18, so the service needs a way to act on harassment or risk. Either participant in a conversation can report the other person's message.

When a message is reported:

1. The administrator sees the report: who reported it, who it is about, the reason and the date.
2. **Open message** shows *only that one message* and the reporter's comment, never the rest of the conversation.
3. Every opening is written to the activity log as `open_reported_message`, with the administrator, the time and the report.
4. The administrator dismisses the report or upholds it. Upholding is also logged. Any further action, such as suspending an account, is a separate, logged step.

## Why encryption at rest, not end-to-end encryption

End-to-end encryption (E2EE) means only the two participants' devices hold the keys. It was considered and not used, for three reasons:

- **Safeguarding of minors.** With E2EE, a reported message could not be read by anyone, so harassment or a child at risk could not be acted on. Child-safety guidance expects a reporting route that works, for example the UK Age Appropriate Design Code and its standards on reporting tools.
- **Teacher review.** A learner sends a report to a teacher, and the teacher writes notes on it. The server has to show that content to the chosen teacher.
- **Recovery.** Learners sign in on shared and school computers. With E2EE, a lost device or browser data would mean lost messages.

**Instead:**

- **Encryption.** Message text, enquiry text, teacher replies, review notes, contact messages and CVs are encrypted in the database with Fernet (AES-128-CBC with HMAC-SHA256). Encrypted values start with `enc1:`.
  - The key is `DATA_ENCRYPTION_KEY` in the portal `.env`; `hosting/set_encryption_key.ps1` creates it once.
  - A database dump or backup without the key does not reveal the text.
- **Administrators are content-blind.** The admin console and API do not return message text, except a reported message as described above.
- **Audit.** Status changes, verifications, plan grants, erasure and every opening of a reported message are recorded in the activity log.

## Operating rules for administrators

1. Open a reported message only to decide on that report.
2. Do not copy private content out of the console.
3. Approve teachers and recruiters only after checking their organization.
   - Pilot procedure: confirm that the organization exists (website or registration number) and that the person works there.
   - Then use **Approve and verify**. The person is notified and gets every feature of their role.
4. Use **Erase** for erasure requests. It removes the account and all learning data. Payment records are kept for accounting without the person's identity.

## Keys and backups

- Back up the `DATA_ENCRYPTION_KEY=...` line, for example in a password manager. Keep it **away from** database backups.
- **Never change or delete the key.** Text encrypted with a lost key cannot be recovered.
- **To rotate the key:**
  1. Put the new key first and the old key after it, separated by a comma: `DATA_ENCRYPTION_KEY=new,old`.
  2. Restart. Old values remain readable and new values use the new key.
  3. Remove the old key only after every row has been re-encrypted.
