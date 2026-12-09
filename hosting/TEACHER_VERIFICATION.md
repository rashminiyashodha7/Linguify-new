# How Linguify verifies teachers (and how to answer the panel)

## In one sentence

A teacher may register with a personal e-mail, but they only become **verified** after an administrator has
checked evidence about their workplace and recorded which checks were made. Even before verification, a teacher
can only ever see learners who **chose** to join their class with its code.

## Why personal e-mail is allowed

- Most Sri Lankan government schools give teachers no staff e-mail on the school's own domain, so a strict
  "work e-mail only" rule would shut out most real teachers.
- Universities do have domains (for example cmb.ac.lk, pdn.ac.lk, sjp.ac.lk, mrt.ac.lk). When a teacher uses one,
  Linguify recognises it and shows it to the administrator as a strong signal.
- E-mail ownership is still proven in every case: a one-time code is sent to the address before the account
  exists.

## The layers (in the spirit of NIST SP 800-63A identity proofing)

| Layer | What happens | Where in the code |
|---|---|---|
| 1. E-mail ownership | 6-digit one-time code before the account is created | identity `auth_routes.send_otp` |
| 2. Declared workplace | Institution name and type, position, optional website, staff page and staff ID, plus a signed declaration that the details are true | `Register.jsx` → `_apply_institution` |
| 3. Automatic signals | Work e-mail or personal mailbox; e-mail domain matches the institution website; institution is on the list of known Sri Lankan institutions (`data/institutions_lk.json`) | `models.known_institution` |
| 4. Human check | The administrator ticks what they actually did (found the teacher on the staff page, contacted the institution, saw a staff ID or appointment letter, confirmed a work e-mail) and adds a note. **Verification is refused until at least one check is recorded.** | admin, user page, "Institution" tab |
| 5. Least privilege | Unverified or not, a teacher sees only learners who joined their class with its code, and sees a learner's answers only when the learner sends them for a review | `classroom_routes`, `teacher_routes` |
| 6. Transparency to learners | The class card shows "Verified teacher" or "Not yet verified", with the institution and position, before a learner shares anything | `MyClasses.jsx` |
| 7. Audit and revocation | Every submission, check and verification is in the audit log with who and when. Changing the institution removes the verification. An administrator can remove the verification or suspend the account at any time. | `_audit`, admin PATCH |
| 8. Safeguarding | Learner–teacher messages stay inside Linguify (no e-mail addresses are exchanged), and administrators can see them | `classroom_routes` |

## Likely panel questions and short answers

**"A personal Gmail is not proof that someone is a teacher."**
Correct, and Linguify does not treat it as proof. The e-mail only proves who controls the account. Proof of
employment comes from the human check (staff page, a call to the school, a staff ID), which is recorded. Until
then the learner sees "Not yet verified".

**"Couldn't someone pretend to be a teacher to reach children?"**
They cannot find or contact learners at all. A learner must type the class code themselves. School students'
accounts need guardian consent, and messages stay on the platform, where administrators can see them. A false
teacher gains no list of students, no contact details and no answers that were not shared with them.

**"Why not require an institutional domain?"**
Sri Lankan schools mostly have no staff e-mail domain, so the system would exclude real teachers while adding
little security. Where a domain exists it is used as a signal, and the verification step works the same either
way.

**"How do you know the administrator actually checked?"**
The system will not verify a teacher unless a check is recorded, and it stores which checks were made, by whom,
when, and with what note, in an audit trail.

**"What if a teacher leaves the school?"**
Changing the institution removes the verification automatically. An administrator can also remove the
verification, or suspend the account, at any time. Learners can leave a class at any time.

**"Is this lawful under Sri Lanka's PDPA (No. 9 of 2022)?"**
- **Purpose limitation.** Only workplace details needed to verify a teacher are collected, and they are used only
  for that.
- **Data minimisation.** The staff ID is optional, and no ID documents are uploaded.
- **Transparency.** Learners are told what a teacher sees before they join.

## In production

- Partner institutions could provide a list of their staff, or a single sign-on (for example the university's
  Microsoft or Google account), which would replace the manual check for those institutions.
- Verification could be renewed every year.
