# Fixes applied to this build (27 Oct 2026)

All changes are marked `Fix (...)` in the code, with the thesis defect number (Chapter 7, Table 7.7).
The patched build passed a 26-check end-to-end test with live Gemini and Whisper (thesis Section 7.5.8).

## Setup step you must do

Add the same new line to the `.env` of **every** service (identity, orchestrator, assessment, learning, portal):

```
INTERNAL_API_KEY=<any long random text, identical in all five files>
```

Services use it to call each other's internal endpoints. Without it, rosters, candidate lists, score saving and
class joining stop working (by design, so outsiders cannot use those endpoints).

Also check that the service addresses in your `.env` files use `127.0.0.1` instead of `localhost`
(for example `IDENTITY_SVC_URL=http://127.0.0.1:5001`), which removes the 2-second delay per call (D03).
Install the new requirement in the portal environment: `pip install scikit-learn==1.6.1`.

## What changed

| Service | Change | Defect / requirement |
|---|---|---|
| All | Malformed `Authorization` header gives 401; role checks on the server (`require_roles`); internal endpoints need `X-Internal-Key` | D01, D02, D05 |
| Identity | Interview Preparation → IELTS; role validated; login without password → 400; class code must exist; secure one-time codes (`secrets`), 5 attempts, one request a minute; mail set up in both app factories | D10, D11, D12, review |
| Orchestrator | Master prompt with target level, part rules, bank exemplars and the quality rubric; Stage A gates; 3 attempts then a bank item; fixed timings; Part 3 linked to Part 2; every part stored with gate results; rubric file name fixed | FR6, D06, D08, D17 |
| Assessment | Whisper word timings and filler-preserving prompt; rule-based metrics (MTLD, rates, pauses, fillers, length fit); validation agent kept; assessor sees question, transcript, metrics and descriptors and returns three criterion scores; range check with one retry; short-answer cap; sync retry and outbox; unavailable data ≠ A1; status colours by CEFR level (B2+ green, B1 amber) | C1–C3, D03, D04, D07, D16, D09 |
| Learning | Part stored; out-of-range scores refused; no duplicate parts on retry; CEFR not half-band rounded; internal endpoints protected | D02, D07, D13 |
| Portal | Teachers see and invite only to their own classes; recruiter id from token; candidates sorted; teachers read only their own messages; only enrolled learners can message; CEFR job model input shape fixed; no invented job suggestions; scikit-learn added | D01, D14, review |
| Web client | Guideline card; previous recording can no longer be re-sent; question and part sent with each answer; cue card shown with bullets; criterion feedback; "response not evaluated" screen kept; five goals; no hard-coded addresses; candidate view needs recruiter login; level badges follow thesis Table 3.4 | FR2, FR4, D09, D18 |
| Data | `data/banks.json` built from the three question banks by `tools/build_banks.py` (used for exemplars, gates and fallback items) | FR6 |

Still open: D15 (band ↔ percentage round trip), bundle size (D18), weighted Stage B question scoring,
pronunciation scoring, in-app teacher replies, shareable profile with suitability score, gamification.

# Product release: design, languages and administration (21 Nov 2026)

Verified with `tools/qa/e2e_test.py`: 42 of 42 end-to-end checks passed (adds approval, suspension, admin access
control, admin overview and right-to-erasure checks), plus screenshots of every page in English, Sinhala and Tamil.

| Area | Change |
|---|---|
| Home page | Public landing page at `/`: hero with a sample result, survey evidence (89 % / 100 % / 63 %), how it works, features, audiences, research basis, pricing teaser, FAQ, footer |
| Design system | Brand colours, Inter + Noto Sans Sinhala + Noto Sans Tamil, shared buttons/cards/inputs/badges (`src/index.css`), logo and favicon, one header for every signed-in role, mobile menus, focused exam layout for the speaking test |
| Languages | Interface in English, සිංහල and தமிழ் (`src/i18n`), chosen in every header, detected from the browser and remembered; missing keys fall back to English; the speaking test itself stays in English; layout adjusted for the longer scripts |
| International | Country field (optional) at sign-up; nothing assumes Sri Lanka except LKR pricing |
| Pages redesigned | Sign-in, 3-step registration (name, country, role, goal), learner dashboard, speaking room, results, teacher workspace, recruiter search and report, pricing, payment return, privacy notice and terms |
| Admin side | New `Admin` role (never self-registered; `tools/admin/create_admin.py`), separate admin console at `/admin`: overview from every service (users, assessments, revenue, levels, countries, languages), users & approvals (approve, suspend, reactivate, erase), payments, assessment quality (review queue, flags, scorer spread, question gates), system health |
| Staff approval | Teacher and recruiter accounts start as *pending* and can log in only after an administrator approves them (`STAFF_APPROVAL_REQUIRED=true` in the identity `.env`); suspended accounts cannot log in |
| Right to erasure | Admin "Erase" removes the user's account, scores, roadmap, sessions, classes and messages in every service; payments are kept for accounting, unlinked from the person (PDPA No. 9 of 2022) |
| Recruiters | Opted-in candidates show their name (email stays masked) |
| Demo data | `tools/demo/demo_data.py seed / clean`: learner with four weeks of history, school student, teacher with a class, recruiter, pending recruiter |
| Fixes | Two files had double-encoded characters (footer "Â©", a comment in auth_routes); logging out no longer clears the language choice; teachers without a licence see licence information instead of a learner allowance |

# Research and integrity improvements (16 Nov 2026)

Verified with `tools/qa/e2e_test.py`: 33 of 33 end-to-end checks passed through the gateway with live Whisper and
Gemini (temporary accounts, removed afterwards).

| Area | Change | Why (review item) |
|---|---|---|
| Sessions | A browser-supplied session id is accepted only for the caller's own open session (3 h); Parts 2–3 need one; a session closes when Part 3 is scored | S1: invented ids gave unlimited free assessments |
| Scoring input | The question is read from the server's session record; an answer for another user's or a closed session is refused | S2: the browser could send an easy question |
| Prompt injection | Learner text fenced as data in every prompt; spoken instructions flagged (`possible_injection`); `tools/research/injection_test.py` | S3 |
| Validation | The validator sees the question; if it cannot decide, the answer is scored but flagged (`validation_unverified`) | S4: fail-open, no question |
| Uncertainty | 3 assessor runs in parallel; median per criterion is the score, spread the uncertainty; spread > 1 band / 10 points → teacher review | R5 |
| Hallucination guard | Quotes in the feedback are checked against the transcript; unverified quotes flagged | quote verification |
| Labels | "Estimated IELTS-aligned band (3 of 4 criteria)"; CEFR level shown; disclaimer; pronunciation "not assessed" | R3 |
| Intelligibility | Experimental indicator from Whisper word confidence, shown but never scored | R3 (exploratory) |
| Whisper | Model loaded once (was reloaded per answer); validation and syntax analysis run side by side | latency |
| Score records | Criteria, metrics, question, transcript, feedback, flags, model, prompt version, ASR model, spread stored per part; missing `part` column added to existing databases | S6, audit trail |
| Recent level | Summary = mean of the last 3 assessments (teacher reviews applied), not the lifetime mean | S5 |
| Improvement index | Normalised gain g = (latest − first)/(max − first), thesis Eq. 3.5 / Section 3.6.5 | R9 |
| Milestones | Evidence-based achievements (first assessment, full exam, 5 sessions, 3-day streak, level up, B2) | 3.6.6 |
| Roadmap | Built from the recent criteria and recurring weaknesses, not one answer | review |
| Human in the loop | Teacher review queue for flagged answers; the teacher's score replaces the AI score; learner sees both | R5, 96 % of teachers want validation |
| Teacher replies | In-app reply to learner messages, e-mailed to the learner; learner sees replies; message text HTML-escaped | 3.6.7 |
| Privacy | Recruiter visibility is opt-in (off by default); school students can never be listed; e-mails masked for recruiters; recruiters cannot open hidden learners | S9, PDPA No. 9 of 2022 |
| Suitability | Transparent score: 100 if the recent level meets the role's required CEFR level, −35 per level below; weakest criterion shown | S8, 3.6.4.2 |
| Job model | Labelled exploratory (34 IT occupations, one input); "relative likelihood"; no prediction for levels it never saw; no invented 6.5/B2 defaults | S7, S8 |
| Status | Missing data shown as "Not assessed" (grey), never as A1/red | D16 |
| Security | Shared JWT secret 64 characters (was 17, below RFC 7518's 32-byte minimum) | logs |
| Web client | Code split per page: first download 219 kB instead of 688 kB | D18 |
| Web client | Recruiter search by role + required level; candidate report rewritten (it always showed "Practice Needed" and called the raw band a suitability score) | review |
| Research tools | `tools/research`: ablation runner (variants A–D), agreement statistics (QWK, Bland–Altman, fairness), Whisper benchmark, gate report, injection test, rating sheet and protocol | R1, R2, R4 |

Still open (Future Work): pronunciation scoring validated against teachers, calibration of AI scores on a human-rated
set, CEFR word-list check that a generated question really is at its target level, guardian consent flow,
learner data export / deletion, real PayHere payments.

# Commercial version: plans, payments and allowances (27 Oct 2026)

Thesis Sections 4.10, 6.4.9, 7.5.9 and 8.4.6. Billing test: 22 of 22 checks passed.

## Plans (LKR)
| Plan | Price | Allowance |
|---|---|---|
| Free | 0 | 1 full assessment a month |
| Learner Plus | 990 a month, or 9,900 a year | 12 assessments a month |
| IELTS Exam Pack | 2,490 once, 45 days | 20 assessments |
| Institution Licence | 250 per learner a month, minimum 30 | 8 assessments a month for every learner in the teacher's classes |
| Recruiter Starter | 0 | 5 candidate profiles a month |
| Recruiter Pro | 14,900 a month | 100 candidate profiles a month |

Plans are defined in `linguify-portal-svc-main/app/billing/plans.py`; change prices there.

## Settings (portal service `.env`)
```
PAYHERE_MERCHANT_ID=<from your PayHere sandbox or live account>
PAYHERE_MERCHANT_SECRET=<the secret PayHere gives for this domain>
PAYHERE_SANDBOX=true            # false when you go live
PAYHERE_NOTIFY_URL=https://<public address>/api/billing/payhere/notify   # must be reachable from the internet
PUBLIC_WEB_URL=https://<address of the web client>
BILLING_DEV_MODE=false          # true only for demonstrations without a merchant account (orders complete without payment)
```
The orchestrator also needs `PORTAL_SVC_URL=http://127.0.0.1:5005` (default) and the shared `INTERNAL_API_KEY`.

## How it works
- A new assessment (Part 1 without a session id) asks the portal's internal `/internal/billing/consume`;
  a used-up allowance returns 402 and the speaking room shows the plans. Parts 2 and 3 are not charged again.
- A recruiter's first opening of a candidate in a month uses one candidate view; re-opening is free.
- Checkout creates a pending order and returns the PayHere form with a server-made hash. Only PayHere's signed
  notification (`md5sig`, amount and currency checked) can mark the order paid and start the plan.
- New web pages: `/pricing`, `/billing/return`; a plan card with remaining allowance on the learner dashboard
  and the staff portal.
