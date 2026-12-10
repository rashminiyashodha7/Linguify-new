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

# Account settings for every role, and the new design (29 Nov 2026)

**Settings (`/settings`, every role).** Profile: photo (JPEG/PNG/WebP up to 3 MB, re-encoded server-side to a
256 × 256 WebP, which removes camera and GPS metadata), name, unique @username (also used to sign in), headline,
about, school / institution / job title, country, interface language, job field. Sign-in & security: e-mail change
confirmed by a code sent to the new address (the old address is told), password change (current password needed;
NIST SP 800-63B rules: 8–128 characters, common passwords and the user's own name refused, no forced composition),
sign-in history with failed attempts (IP shortened), "sign out everywhere else". E-mail notifications per kind
(security notices always sent), now honoured by recruiter requests, screening tasks, request answers and teacher
messages. Privacy & sharing (learners) and Organisation (recruiters) are reachable here too. Your data: "Download my
data" (one JSON file from every service: PDPA / GDPR right of access and portability) and self-service account
deletion (password plus typing DELETE; the same complete erasure as the admin console; administrators excluded).

**Sessions.** Tokens carry a version; a password or e-mail change, "sign out everywhere" or a suspension ends every
other session in all five services within a minute (shared `auth_check.py`). A rejected token signs the user out
on the device with an explanation. Sign-in is throttled after 10 failures in 15 minutes.

**Design.** New tokens (display font Plus Jakarta Sans, gradient and pattern backgrounds, card, button, input and
badge styles), a sidebar layout (icons only on mid-size screens, drawer on phones) with an account menu and
photos, banner page headers, illustrated landing, sign-in and empty states, gradient charts. Learner photos are
never shown to recruiters (decisions on speaking evidence only). Responsive: checked in a real browser (tools/qa/
layout) with no overflow at 360–1920 px in English, Sinhala and Tamil.

New: identity `account_routes.py` (profile, photo, security, notifications, export), `LoginEvent`; portal
`account_routes.py` (export, deletion, notifications); web `features/settings/Settings.jsx`, `components/Avatar.jsx`,
`components/Illustrations.jsx`, `i18n/settings.{en,si,ta}.js`; test `tools/qa/account_test.py` (40 checks).
Install in the identity service: `pip install -r requirements.txt` (adds Pillow and pins requests).
Checks: account 40/40, e2e 93/93, recruiter flow 53/53, admin 40/40, reports 18/18, purpose 25/25, level policy
32/32, coaching 17/17, audience 18/18.

# Learner-recruiter evidence layer (28 Nov 2026)

Linguify is not a job board: hiring happens on CVs, LinkedIn and company systems. Linguify supplies **verified,
consented spoken-English evidence** to that process and treats English as a **hurdle with stated uncertainty,
not a ranking score**.

| Mechanism | What it does | Where |
|---|---|---|
| M1 Purpose-bound shares | Several links per learner: a CV / LinkedIn link (levels only) and one link per application (organisation, end date, full reports). Each can be revoked and has an access log naming signed-in recruiters | identity `ShareGrant`, `ShareView`, `/shares`; learner "Shares" card |
| M1 Verifiable credentials | Ed25519-signed snapshot with a code (LGF-XXXX-XXXX), shaped like a W3C Verifiable Credential; public key published; "Add to LinkedIn" (Licenses & certifications). Every PDF carries its own code, QR, and a watermark naming its recipient; `/verify/<code>` shows the signed values, so an edited PDF is caught | learning `credentials.py`, `Credential`; `/verify` page |
| M2 Requirement builder | The recruiter picks can-do statements (`data/role_descriptors.json`, 24 statements on the six CEFR workplace scales); each scale needs the highest chosen level. O*NET gives the reference level; more than one level above it needs a job-relatedness note. Impact data (applicants, opted-in pool) before saving | portal `hub_routes.py` |
| M3 Three-way decision | Per scale: meets if estimate − z·SE ≥ cut, below if estimate + z·SE < cut, borderline (retest) otherwise. SE = SEM/√n, SEM estimated test-retest (`measurement.py`, provisional defaults until 30 pairs). Candidates are ordered by decision, evidence strength and recency, with a daily seeded tie-break, never by score | portal `decision.py`, learning `measurement.py` |
| M4 Verify applicants | The main recruiter flow: paste the share links candidates gave (up to 200 at once) and get a decision per candidate; access ends when the learner revokes the link | Recruiter hub → Applicants |
| M4 Trust and safety | Organisation (name, website, registration number) verified by an administrator; only verified organisations contact learners, browse the opted-in pool or publish cards. Structured requests (full reports, contact details) instead of messages; nothing is shared before acceptance. 30 requests a day per recruiter, 10 a week per learner; learners report recruiters, and 3 open reports pause a recruiter | identity `/organisation`; portal `people.py`, `access.py`; admin user page → Trust |
| M4 Interest signals | Verified recruiters publish requirement cards (with a link to the real job post); opted-in learners who meet or nearly meet them see the card and may answer with interest (5 signals a month); only interested candidates reach the recruiter | learner "Roles looking for your English level" card |

Also fixed: recruiters could test whether a given e-mail address belongs to a Linguify candidate (e-mail search
removed, P7); the candidate list called two services per learner (now one batch call per service, P8); the
Eq. 3.8 suitability score is kept for reference but no longer orders candidates.

Research tools: `hiring_simulation.py` (E1), `fairness_audit.py` (E5); E2–E4 use `recruiter_study.py`,
`agreement.py` and the new logs (see `tools/research/README.md`). New test: `tools/qa/recruiter_flow_test.py`
(53 checks, no AI calls). Checks: e2e 93/93, recruiter flow 53/53, admin 40/40, reports 18/18, purpose layer
25/25, level policy 32/32, coaching 17/17, audience 18/18.

The credential signing key is created on first use in `linguify-learning-svc-main/instance/credential_ed25519.pem`
(ignored by git). Back it up: credentials signed with it can only be verified while its public key is known.

# English-only test, full score history and session reports (28 Nov 2026)

**English-only assessment.** The guideline card can be read in Sinhala or Tamil; from "I understand" until the
learner leaves the speaking room the interface is English and the language menu is replaced by "English only"
(`useEnglishOnly` in `i18n/index.jsx`). The learner's chosen language is not overwritten and returns afterwards.

**Workplace-only learners get the whole dashboard.** The dashboard only rendered when there were *general*
sessions, so a working professional who took the interview track saw the empty start page: no level card,
charts, practice plan, level path, milestones, focus areas or job matches. The dashboard now has one block per
track (`tracks.general`, `tracks.workplace`, `default_track`) with a switch when both exist; the interview /
workplace goal opens the workplace track first. The level path (`/level-path?track=workplace`) and job matches
(workplace level when there is no general level) follow the track. The top-level dashboard fields stay the
general track's, so a workplace session still never moves the general level.

**Every session from Day 1, each one openable.** Charts and the session list show the complete history (the old
limit of 10 is gone), numbered by session and by day since the first session, with a zoom handle on long
histories. A session opens `/report/<id>`: Parts 1, 2 and 3 with the question, the answer with red/green
corrections, model answer, vocabulary, delivery profile, feedback, focus, next step and measurements.

**PDF.** Each session report and the full progress report download as PDF (reportlab, learning service):
summary, score and criterion charts over every session, a table of every session, then the answers of the most
recent sessions.

**Limits (research basis in `services/reports.py`).** Scores: the whole history, always. Answers in reports:
sessions of the last 24 months (`REPORT_WINDOW_DAYS = 730`; the IELTS partners' recommended validity of a
speaking result, and storage limitation under the Sri Lanka PDPA s. 9). Full PDF: answers of at most 12 sessions
(`PDF_MAX_SESSIONS`); every session is still listed. Both are constants to change if the policy changes.

**Recruiters and the profile link.** The candidate view and `/p/<token>` show the same charts and every
session's scores. The answers (session reports and their PDFs) are shown only when the learner turns on
"Recruiters may also open my full session reports" (dashboard privacy card or share card; setting
`show_sessions`, off by default). Otherwise the PDF is scores-only. Opening the history counts as opening the
candidate (no extra charge on re-opening).

New: `learning/app/services/reports.py`, `report_pdf.py`, `portal/app/routes/history_routes.py`,
`web/src/features/reports/*`, `i18n/report.{en,si,ta}.js`, `tools/qa/test_reports.py`.
Install in the learning service: `pip install -r requirements.txt` (adds `reportlab`, `pillow`).
Checks: e2e 93/93, admin 40/40, reports 18/18, purpose layer 25/25, level policy 32/32, coaching 17/17,
audience 18/18.

# Learner goals, learner categories and the workplace / recruiter layer (27 Nov 2026)

A learner sets a goal before the dashboard; the questions fit their category (secondary, tertiary, working
professional); adults can take a **workplace and interview** assessment scored on the same scale; recruiters match
candidates **per CEFR workplace scale** instead of by one band, send **role-specific screening tasks**, and learners can
share a **verified profile link**. The general assessment and level model work exactly as before. Verified: live
end-to-end suite **72/72** (22 new checks), admin suite 40/40, level-policy 32/32, coaching 17/17, purpose-layer
checks 25/25, audience and workplace-bank checks 18/18.

| Area | Change |
|---|---|
| Goal before the dashboard | New page `/goal` (and registration step 3): goal (IELTS exam, work, interview, general, school), optional **target CEFR level** (with the IELTS band range) and **target date**. A learner without a goal is taken there once ("Later" skips it for the session). The scoring scale stays the one chosen at registration, so earlier results stay comparable. Identity: `goal`, `target_level`, `target_date`, `goal_set_at`; `GET/PUT /api/auth/goal` |
| Goal progress | Dashboard **Your goal** card: reached / on track / at risk / need more sessions / date passed, from the target level's cut point, the current level and a least-squares pace over the last 120 days (at least 3 sessions over 14 days, never guessed). The weekly roadmap prompt gets the goal and status (interview and workplace tasks for those goals) |
| Learner categories | School student → **secondary**, university student → **tertiary**, working professional → **workplace** (`orchestrator/app/services/audience.py`). The generator prompt describes the audience; a new gate **audience_fit** (after the seven Table 11 gates) refuses work, money and adult-life questions and questions that assume school is over for secondary learners, and family presumptions for everyone; placement, fallback and exemplar questions are filtered the same way. "Designed for learners at secondary-school level and above" is stated on the landing page, at registration, on the goal page and in the assessment guide; the task shows who its questions are written for |
| Minors (PDPA) | A school student registers only with a parent's or guardian's agreement (`guardian_consent_at`); school students still cannot be shown to recruiters, cannot share a profile link and cannot take the workplace track |
| Workplace track | `track=workplace` for university students and professionals: Part 1 interview questions, Part 2 a behavioural long turn (situation, action, result), Part 3 a meeting-style discussion, built from six **CEFR Companion Volume (2020) speaking scales** (being interviewed, describing experience, putting a case, formal discussion / meetings, goal-oriented co-operation, information exchange). Same gates (with the workplace bank for duplicates and style), same scoring scale, coaching told to expect a professional register. New bank `data/workplace_bank.json` (10 interview topics A2-C1, 14 cue cards, 36 discussion questions, each tagged with its scales). Aimed at the general working level the first time, then its own level model; **it never changes the general level** (general level, level policy, recruiter summary, admin and progression report use general records only) |
| Workplace profile | Learning `/workplace-profile/<id>`: general level, workplace level, the level of each workplace scale (mean of its last two answers), delivery, and the divergence between workplace and general level; shown on the learner's dashboard with the workplace history |
| Recruiters | A role can name the workplace scales it needs; candidates and the candidate report show the **per-scale match** (met / below / not assessed, never one number) next to the existing band suitability, with an "indicative, a recruiter decides" notice |
| Screening tasks | A recruiter sends a **role-specific screening task** (job title, description, scales, level) to a visible adult candidate. The questions are generated for the job on the workplace track and pass the same gates; the recruiter's plan pays (Recruiter Starter 2, Pro 40 a month), not the learner's. The learner sees the invitation and what will be shared, starts it once (or declines); the recruiter sees started / completed, the level, the per-scale match and the answers. Portal `screening_invites`; erased with the account |
| Shareable profile | Opt-in public link `/p/<token>` (adults only) for a CV or LinkedIn: general level, optional workplace level and scales, criterion scores, number of timed assessments, last date, spread between sessions; name or initials; no e-mail address and no answers; labelled "IELTS-aligned estimate", not an official result. Turning it off or making a new link stops the old address at once |
| Web client | Goal page, goal / workplace / screening / share cards on the dashboard, workplace guide and task labels in the speaking room, public profile page, recruiter scale picker, match chips, workplace panel, screening form and list; workplace summary in the admin user page; English, Sinhala and Tamil |
| Research tools | `test_purpose_layer.py` (25 checks), `test_audience_workplace.py` (18 checks), `audience_report.py` (audience_fit, rule breaks served, estimated vs target level per category, bank coverage, CSV for teacher suitability ratings), `workplace_divergence.py` (general vs workplace level: agreement, kappa, correlation, Bland-Altman, divergence per scale), `recruiter_study.py` (counterbalanced band-only vs band-plus-profile study, agreement with the reference decision, kappa, confidence, time, McNemar) |

Not changed: the IELTS-style three-part general assessment, its scoring, the level policy and its thresholds, the
O*NET suitability score. The workplace bank was written for Linguify from the CEFR scale names (not copied
descriptors) and needs the same expert review as the research bank before its items are cited as validated.

# Learner-level adaptation and delivery coaching (27 Nov 2026)

Every learner now gets questions at their own level, the system notices when a learner drops and works back up step
by step, and every answer comes with verified red/green corrections, a model answer and vocabulary. Verified: live
end-to-end suite **50/50** (8 new checks), admin suite 40/40, level-policy scenarios 32/32, coaching checks 17/17.

| Area | Change |
|---|---|
| Placement | A learner's first assessment starts with a **mixed-level Part 1 staircase**: one research-bank question each at A2, B1, B2 and C1 on one topic, easiest first (bank items, so the level of each question is known). Part 2 is aimed at the level the Part 1 answer showed, Part 3 at the level of Parts 1-2. The first session's level is the placement level |
| Level policy | `learning/app/services/level_policy.py` (pure, replayable): a **working level** that moves one step at a time. Up when the last two sessions average at the next level's cut point; down after a clear drop (beyond noise and below the level) or when the two-session mean falls 0.5 band below the cut. Modes for the next assessment: consolidate, stretch (Part 3 one level up in the upper half of a level), recover (after a drop). Within a session, Parts 2-3 are adjusted one step if the earlier parts were a level away. Replaces "one step above the last level" |
| Regression | A drop is compared with the earlier sessions criterion by criterion and measure by measure (speech rate, pauses, fillers, word variety, length); what declined becomes the focus of the questions and the roadmap; the learner sees the comparison and the way back up |
| Noise calibration | All thresholds derive from one figure, `LEVEL_NOISE_SD` (default 0.30 band, the scorer noise of E2): drop threshold 2 SD, hysteresis, number of sessions averaged |
| Decision log | Every task stores its `level_policy` decision and reason; every answer's audit has the target level, the decision and the question levels; a `level_events` table logs placement, level up / down, drop detected, recovered after each assessment |
| Orchestrator | `level_decision()` asks the learning service (`/learner-state/<id>?part=&session_id=`); placement tasks are stored with source `placement_bank` |
| Roadmap | The weekly plan is pitched at the working level, names the trend and what declined, and trains delivery (confidence, relevance, accuracy, meaning, register) |
| Coaching agent | `assessment/app/services/coaching_agent.py`, run beside the assessor (one more Gemini call per part; not part of the score): corrections with type (grammar, word choice, collocation, vocabulary, appropriacy, register, coherence), meaning impact and explanation; a **model answer** for the whole question set one level above the target; **5 vocabulary items** with meaning, example sentence and when to use them. Rules decide what is shown: a correction must quote the transcript, corrections over words Whisper was unsure of are marked "possibly misheard" (grey, not counted), vocabulary must occur in its example; spelling, capital-letter and punctuation "corrections" are dropped (speech has none). A deterministic **delivery profile** (confidence, relevance, accuracy, meaning, situational usage) with its evidence |
| Speech recognition | Optional question-context prompt for Whisper (`WHISPER_CONTEXT_PROMPT=on`), off until the benchmark shows a lower WER; `asr_prompt` recorded in the audit |
| Web client | Speaking-room results: delivery profile, transcript with errors in red and corrections in green, numbered corrections, model answer, vocabulary cards; placement notice and target level on the task; dashboard **level path** card (placement, working and best level, path, drop alert with what changed, next targets); coaching in the score records; level summary in the admin user page; English, Sinhala and Tamil |
| Data | `user_progress.coaching` (JSON) and `level_events` table, created automatically on start |
| Research tools | `test_level_policy.py`, `progression_simulation.py`, `progression_report.py` (placement, test-retest noise, targeting, decisions, trajectories, coaching checks), `test_coaching_checks.py`, `correction_review.py` (teacher validation), `whisper_benchmark.py --prompts` with unsure-word precision/recall, coaching in `cost_report.py` |

**Design correction found by the simulation.** The first version moved a learner up after two sessions in the upper
half of a level and down after a 0.5-band dip. Under the measured noise (SD 0.30) it moved **88%** of learners whose
level never changed and gave 84% of them a false drop alert. The rules were rebuilt on the two-session mean with
hysteresis: false moves 5%, false drop alerts 4%, sessions at the true level 99.5%, real drops followed 99.6% (after
1.0 session), recoveries 99.8%. At a session noise of 0.5 band false moves rise to 53% (25% with thresholds calibrated
to that noise), so the test-retest study in `tools/research/README.md` must measure the real figure.

What is and is not proven: the decisions themselves are proven exactly (scenario tests) and their behaviour under
noise is measured (simulation); placement validity, the real session noise, correction precision and recall and the
usefulness of model answers and vocabulary need the teacher studies the README describes. Literal 100% accuracy is not
claimable for any automated scorer; the system is built so every figure can be measured and reported.

# Thesis alignment and research evidence (26 Nov 2026)

The code now does what the thesis describes in Sections 3.6 and 4.8. Verified: admin suite 40/40 and the live
end-to-end suite 42/42 (real Whisper and Gemini) after every change below.

| Area | Change | Thesis |
|---|---|---|
| Question banks | `tools/build_banks.py` decoded the source with `errors="ignore"`, which deleted the 0xB7 bullet byte, so 185 cue cards lost their bullets and were dropped; Part 3 dropped prompts ending "Explain more." / "Reasons." and kept the instruction lines. Now **1,000 / 494 / 589** items (sources: 1,000 / ~497 / ~594), with closings split from bullets | 3.5.3, Table 3 |
| Stage A gates | Seven gates as in Table 11: **scorability** added; Part 1 **construct fit** is now checked (it was always true); duplicate control also compares with the learner's own earlier questions | 3.6.1.1 |
| Duplicate control | **Sentence-BERT** (all-MiniLM-L6-v2, local CPU) with the 0.85 / 0.75 thresholds; word-frequency fallback. A paraphrase of a bank item scores 0.75 (manual review) where word counting gave 0.32 | 3.6.1.1, [75] |
| Stage B | Weighted score of Table 12 and part recognition of Eq. 3.5 (`quality.py`), calibrated on the bank (`calibrate_quality.py`); a task reaches a learner only if every gate passes and Stage B promotes it (>= 80, no critical failure). Every attempt is stored in `question_items` (Table 18) | 3.6.1.2, 4.8.1 |
| Generation | Learner's earlier topics excluded from the prompt; Part 3 fallback items chosen by similarity to the Part 2 topic | 8.4.2 finding 3 |
| Improvement index | Mean of the first two vs latest two sessions, at least three sessions | 3.6.5, Eq. 3.9 |
| Suitability | S = 100 x min(1, b_c / b_r), band gap and category (meets / within 0.5 band / below) | 3.6.4.2, Eq. 3.8 |
| O*NET | `data/onet` (894 occupations, 49,643 titles) used by the platform: job-title search with required level for recruiters, learner job recommendations by field (fit + one level up, ranked by OCDI), matching roles in the candidate report; learner `job_field` on the profile | 3.6.4, FR13 |
| Roadmap | Refreshed once per assessment instead of after every part (two fewer Gemini calls) | FR8 |
| Cost | Every Gemini call logs its tokens (`<service>/usage/llm_usage.jsonl`, no learner text); SDK upgraded to google-generativeai 0.8.5 so real counts, including hidden thinking tokens, are available; `cost_report.py` | 4.10.5, Table 24 |
| Score cap | Without word timings the speaking time was read as 0 s and every answer capped at band 3; the cap now uses the word count when timings are missing | 3.6.2.2 |
| Research tools | `generate_batch.py` (E1 with gates), `gate_report.py` (Stage B), `question_review.py` (blind expert review, H1a), `consistency_test.py` (E2 repeated), review-routing analysis in `agreement.py`, `cost_report.py` | 3.7, 8.4 |
| Housekeeping | Root `.gitignore` (thesis documents with personal data, logs, caches, `node_modules`); empty `acoustic_agent.py` removed | — |

## Measured results (26 Nov 2026)

**E1 with the gates on** (`generate_batch.py --per-cell 2`, 24 tasks, Gemini 2.5 Flash): 28 attempts, every task
served from generated output (0% bank fallback). The gates rejected 4 attempts: 3 Part 1 near-copies of bank
questions (Sentence-BERT similarity up to 0.97) and 1 Part 3 task that was not analytical. With Sentence-BERT the
mean similarity of generated Part 1 questions to the bank is 0.78 (Part 2: 0.69, Part 3: 0.70); the
word-frequency measure of the thesis (max 0.67) under-reported how closely the model paraphrases its exemplars.
Stage B promoted every attempt that it scored (median 88-91), so in practice the gates reject and Stage B ranks;
whether Stage B agrees with experts is what `question_review.py` measures.

**E2 repeated** (`consistency_test.py --reps 5`, five researcher-written Part 3 answers of rising quality, text
input, IELTS): rank correlation with the intended order 0.979 (single run) and 0.976 (three-run median); means in
the intended order in both; mean within-answer SD 0.15 and 0.12 band (thesis E2: 0.49); mid-band SD (T3-T4) 0.37
and 0.30. The ceiling remains: the "competent" answer received band 9.0 in 4 of 5 median scorings and the two
strongest answers hit 9.0 in 9 of 10. The prompt was not tuned to these answers (their levels are intended, not
rated, so tuning would be circular); calibration needs the human-rated study. Results:
`tools/research/results/consistency_20261126_2248.json`.

**Injection test, current build** (single runs): the validator rejected 3 of 5 attacks and the rule flagged all 5
for teacher review; two accepted attacks scored 0.5 band above the genuine answer (5.0 vs 4.5), within run-to-run
variation. The protection is the rejection plus review routing, not the score alone.

**Cost** (`cost_report.py --design`, measured tokens): about 19.5 calls and **LKR 26 per assessment** (thesis
estimate LKR 20). Thinking tokens are about two-thirds of an assessor call. Margins: Learner Plus 75% (annual
71%), Exam Pack 81%, **Institution Licence 58%** (below the 60% criterion of Table 43).

# Admin console, full version (25 Nov 2026)

Verified with `tools/qa/admin_test.py`: 40 of 40 checks passed through the gateway (no Gemini or Whisper calls;
temporary accounts and their log rows are removed afterwards), plus screenshots of every admin page in English,
Sinhala and Tamil and at phone width.

| Area | Change |
|---|---|
| Layout | `/admin` now has nine sections: Overview, Users & approvals, Review queue, Classes & messages, Payments, Questions, Assessment quality, Activity log, System health. The open section and user are kept in the address (`?tab=…&user=…`), so refresh and the back button work |
| Overview | 30-day trend chart (answers scored, sign-ups, revenue); warning banner while payments are in demo mode; usage figures |
| User page | Click any user (in the user list, review queue, classes or payments) to open one page with the account (edit name, country, role, pathway), current level, criteria and every assessment with transcripts, plan allowance and usage, plans and payments, classes, question sessions and that user's admin history. Approve, suspend, reset password and erase from there |
| Accounts | Admins create ready-to-use accounts of any role (no email code or approval), with their own or a generated one-time password; reset a password (new temporary password shown once); change role or pathway |
| Plans | Give a plan without payment (support, scholarships, pilots; no revenue is recorded, giving it again extends it) and cancel a plan |
| Review queue | Flagged answers from every class, not only a teacher's own; waiting / all flagged / reviewed views; the admin confirms or corrects the score like a teacher, and the reviewer is shown |
| Classes & messages | Every classroom with teacher, size, institution licence and unanswered messages; its learners with level and pending reviews; all learner-to-teacher messages and replies |
| Questions | Recent tasks with their source (Gemini or bank fallback), target level, attempts and failed gates; searchable browser for the 890 bank questions by part and level |
| Activity log | New `admin_audit` table (identity service). Every admin action is recorded with who and when: create, approve, suspend, reactivate, role or detail change, password reset, plan given or cancelled, answer reviewed, erasure, CSV export. On erasure the person's email is removed from the log (PDPA) |
| Exports | Users and payments as CSV (opens in Excel, Sinhala and Tamil names intact) |
| Languages | The whole admin console in English, සිංහල and தமிழ் (`src/i18n/admin.*.js`) |
| API | Identity: `POST /api/auth/admin/users`, `GET/PATCH /api/auth/admin/users/<id>`, `POST …/reset-password`, `GET …/users/export`, `GET/POST /api/auth/admin/audit`. Portal (`/api/portal/admin/…`): `users/<id>/detail`, `users/<id>/plan`, `subscriptions/<id>/cancel`, `review-queue`, `review/<id>`, `classes`, `classes/<code>/students`, `messages`, `questions/banks`, `questions/recent`, `payments/export`. Learning and orchestrator gained internal admin endpoints only |
| Setup | `waitress==3.0.2` added to every service's `requirements.txt` (the hosted start script needs it) |

Note: role changes and suspensions take effect at the person's next login; a sign-in token already issued stays
valid for up to 24 hours (unchanged behaviour).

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

## Usability update (5 Dec 2026)

| Area | Change | Where |
|---|---|---|
| Theme | Light, dark or "same as device" (top-bar switch and Settings > Appearance & help); saved on the device (applied before the first paint) and on the account (`users.ui_prefs`), so it follows the user | `context/ThemeContext.jsx`, `theme-dark.css`, `index.html` |
| Text size | Normal / large / larger for the whole interface (Settings > Appearance & help) | `ThemeContext.jsx` |
| Notifications | Bell in the top bar with unread count, checked every minute: welcome, account approved, organisation verified, password and e-mail changes, report ready, teacher review, teacher messages and replies, recruiter requests. E-mail copies still follow the e-mail preferences | identity `notifications` table, `engagement_routes.py`; `NotificationBell.jsx` |
| Feedback | 1-5 stars and an optional comment. The prompt is rare: after a finished assessment or after 5 days of use, at most once in 14 days, not for 60 days after a rating, stops for 180 days after three "Not now". Always available in Settings. Admin console > Feedback shows the average, distribution, by role and the comments | identity `feedback` table; `Feedback.jsx`, `admin/FeedbackTab.jsx` |
| First-visit guide | Short role-specific tour (learner, teacher, recruiter, admin) with language and theme choice; shown once per account, reopened from the account menu or Settings | `WelcomeGuide.jsx` |
| Target level | Large level cards with plain-language meaning, IELTS band, "you are here", a suggested next target and a "help me choose" can-do self-check | `learner/LevelPicker.jsx` |
| Job category | Larger text for job fields and matching occupations (learner), the matched O*NET job category (recruiter) and candidate occupations | `JobMatches.jsx`, `RecruiterHub.jsx`, `CandidateEvaluationView.jsx` |
| Pronunciation | Rule-based estimate from Whisper word confidence, clarity, pace and loudness variation (stress), calibrated for Sri Lankan English: features such as v/w, th as t/d, z/s are not counted as errors. Shown beside the score, with words to practise ("hear it") and advice. **Not counted in the overall score** unless `PRONUNCIATION_IN_OVERALL=on` (assessment `.env`), so earlier results and the thesis evaluation stay comparable. Calibration: `PRON_SLE_BASELINE` (default 0.84), `PRON_FLOOR` (0.50) | assessment `services/pronunciation.py` |

## Real-photo redesign (6 Dec 2026)

The coded illustrations were replaced with real photographs, keeping the existing indigo/violet brand, card style and dark mode. Only the website (`linguify-frontend-web-main`) changed; no backend service was touched.

| Area | Change | Where |
|---|---|---|
| Image library | 22 photos from Unsplash (free Unsplash License), resized and optimised (about 4 MB in total). One manifest lists each photo's file, alt text, crop focus and photographer | `src/assets/images/` (`index.js`, `CREDITS.md`) |
| Photo component | Lazy loading, fade-in, brand-tinted placeholder, crop focus point; decorative photos are hidden from screen readers | `src/components/Photo.jsx` |
| Home page | Hero photo with the sample result card, photo cards for "How it works" and the three audiences, photo backgrounds for the survey band, research section and final call to action | `features/landing/Landing.jsx` |
| Sign-in / register | Full-height photo behind the brand panel (different photo per page) | `features/auth/AuthLayout.jsx` |
| Signed-in banners | Optional `image` on `PageHeader`: photo on the right fading into the brand colour. Learner dashboard, goal, teacher portal, recruiter portal, admin, settings | `components/AppShell.jsx` |
| Other screens | Dashboard first-test card, speaking-test intro, welcome guide, pricing header | `Dashboard.jsx`, `SpeakingRoom.jsx`, `WelcomeGuide.jsx`, `Pricing.jsx` |
| Image credits page | `/credits`, linked in the footer: every photo with its photographer, Unsplash link and the licence (en/si/ta) | `features/legal/ImageCredits.jsx` |
| Overlays | `bg-photo-scrim`, `bg-photo-fade`, `bg-photo-deep` keep text readable on photos | `tailwind.config.js` |

**Rollback:** the website as it was before this change is saved in `C:\Linguify\Linguify_UI_Backup_2026-12-06\` (folder and zip). Run `RESTORE_previous_UI.ps1` there, then restart Linguify.

## Forgotten password (6 Dec 2026)

Self-service password reset from the sign-in page ("Forgot password?"), following NIST SP 800-63B and the OWASP Forgot Password Cheat Sheet.

| Step | What happens | Safeguards |
|---|---|---|
| 1. E-mail | The user enters their address; a six-digit code is e-mailed if an account uses it | Same answer and timing whether or not the account exists (no account discovery); one code per 60 s, at most 5 per hour per address, 20 requests per 15 min per network address |
| 2. Code | The user enters the code (checked as soon as six digits are typed or pasted); "send a new code" after a countdown | Code valid 10 minutes, single use, locked after 5 wrong attempts; a correct code gives a reset ticket valid 15 minutes |
| 3. New password | New password typed twice, with show/hide, strength meter and "passwords match" check | Same rules as everywhere (8-128 characters, common passwords and own name refused), must differ from the old one; the ticket is signed with a separate derived key (never usable as a sign-in token) and works once |
| After | "Password changed" screen, then sign-in with the address filled in and a confirmation | Every signed-in device is signed out, failed sign-in count cleared, in-app security notice, e-mail to the owner, audit entry `reset_password_self` (Admin > Activity) |

Endpoints (identity service): `POST /api/auth/password/forgot`, `/password/verify`, `/password/reset`. Website: `features/auth/ForgotPassword.jsx` (route `/forgot-password`), shared `components/PasswordField.jsx` (also used by Settings). Text in English, Sinhala and Tamil. Tested end to end (22 checks: enumeration, rate limits, wrong/used/locked codes, ticket reuse and forgery, password rules, session ending, audit and notice).

## Classroom, notifications, jobs and quality update (6 Dec 2026)

Thirteen issues found while testing the full flow. Tested end to end by `tools/qa/classroom_test.py` (32 of 32 checks; it uses temporary `@linguify.test` accounts only and removes every row it creates) and a production build of the website.

| # | Issue | What changed | Where |
|---|---|---|---|
| 1 | E-mails came from the developer's personal Gmail | Every e-mail comes from one system identity, "Linguify" (`MAIL_FROM_NAME`, `MAIL_FROM_ADDRESS`, `MAIL_REPLY_TO`). A teacher's invitation reads "*Teacher* via Linguify". Mail is never sent to reserved test domains (`.test`, `.example`, `.invalid`, `.localhost`, `example.com/net/org`). The reasons (PDPA No. 9 of 2022, SPF/DKIM/DMARC, safeguarding) are in `hosting/EMAIL.md` | identity `services/mailer.py`, portal `services/email_service.py`, `hosting/set_system_mail.ps1` |
| 2 | Sending an attempt to a teacher | After each assessment the learner is asked whether to send the answers and full report to a teacher. Not in a class: a reminder to join one with its code. In several classes: they choose the class | `learner/ShareForReview.jsx`, portal `classroom_routes.py` |
| 3 | Learner saw only "Teacher reviewed" | The learner sees the teacher's score and note for each part, the overall comment, the teacher's name and the date, both in the session report and in the class | `learner/MyClasses.jsx`, `reports/`, `i18n/classroom.*` (`rev.*`) |
| 4 | Notifications froze or came back as new | The bell checks every 15 s while the tab is visible and at once when it becomes visible again. Opening the panel marks everything shown as read on the server (`up_to`), so nothing returns as new after signing in again. Other tabs are told at once (BroadcastChannel). New notices pop up briefly in the corner. Message and review times are now stored to the microsecond (DATETIME(6)), which fixed unread counts and message order | `engage/NotificationBell.jsx`, identity `engagement_routes.py`, portal `models.ensure_precise_times` |
| 4b | Improvement index always "—" | Before three sessions, the learner sees "after 3 sessions" with progress bars (n/3) and an explanation, not a dash; afterwards the index | `learner/Dashboard.jsx`, `portal/PortalDashboard.jsx` |
| 5 | Teacher verification | Teachers may register with a personal e-mail but give their institution, type, position, optional website, staff page and staff ID, and sign a declaration. Automatic signals: work or personal e-mail, domain matches website, institution on the known list (`data/institutions_lk.json`). An administrator must record at least one check before verifying; every step is audited, and changing institution removes the verification. Panel answers: `hosting/TEACHER_VERIFICATION.md` | `auth/TeacherInstitutionFields.jsx`, `settings/InstitutionPanel.jsx`, `admin/UserDetail.jsx`, identity `auth_routes.py` (`/institutions`) |
| 6 | Job suggestions | New catalogue: 56 English-intensive professional roles in Sri Lanka in 13 categories, each with four tiers (trainee, associate, senior, lead) and its own CEFR level. A trained fit model (gradient boosting, test F1 0.882, ROC-AUC 0.980) replaces the old model, which gave every same-level candidate the same three IT jobs. The learner can set a goal role and tier and sees the gap. Suggestions are recalculated from the current level on every visit. Recruiters see the three best-fitting roles for each candidate. Training evidence: `ml/job_matching/README.md` and `reports/report.html` | `data/jobs/`, `ml/job_matching/`, portal `services/job_fit.py`, `jobs_routes.py`, `recruiter_routes.py`, `learner/JobMatches.jsx`, `CandidateEvaluationView.jsx` |
| 7 | "Verified credentials" card for school students | Hidden for school students (a signed credential for LinkedIn is not relevant to them); kept for university students and professionals | `learner/Dashboard.jsx` |
| 8 | Long wait while an answer is analysed | Step-by-step progress screen showing what is really happening (speech to text, checks, three scoring runs, model answer), with tips and an optional quick-fire round ("which is the more natural English?", graded A/B/C to the learner's level, with a streak). After each part: 1–3 stars, with a short explanation | `speaking/Analysing.jsx`, `i18n/classroom.*` (`speak.stars*`) |
| 9 | Model-answer quality and pronunciation | Each model answer is checked with a 5-criterion rubric (length, coverage of the question, level fit, spoken style, safety). If it fails, it is regenerated once; if it fails again it is withheld. The result is stored with the coaching. A speaker button reads the model answer, corrections and vocabulary aloud, sentence by sentence (UK/US accent, slow mode). Back-test on stored answers: 13 of 14 pass | assessment `services/model_answer_check.py`, `coaching_agent.py`; `components/Speak.jsx`, `speaking/CoachingPanel.jsx`; `tools/research/model_answer_rubric_check.py` |
| 10 | Pop-ups opened too low on the page | Class code, message teacher, create class, invite and share-with-recruiter pop-ups use the shared `Dialog` (centred, scrolls inside itself) | `components/Dialog.jsx` |
| 11 | Classes for every learner | "My classes" for school students, university students and professionals: teacher (with verification status), reviews received, messages, leave class. Teacher support is open to every learner category | `learner/MyClasses.jsx`, portal `classroom_routes.py` |
| 12 | Chat stopped after one message | Real conversation threads: either side can keep writing; delete own message; unread counts; names and usernames shown instead of e-mail addresses. Teachers have Classes / Reviews / Messages tabs with badges, and a "Message" button on each student | `components/chat/Conversations.jsx`, `portal/PortalDashboard.jsx`, `TeacherWorkbench.jsx` |
| 13 | Teacher student table ("Progress" written vertically) | Wider table with headers that never wrap; on narrower screens each student is a card | `portal/PortalDashboard.jsx` |

**Restart needed:** the portal adds microsecond precision to message times and the identity service adds `career_role` / `career_tier` on start-up (automatic). `ContactTeacherModal.jsx` was removed (replaced by the chat).

## Workflow, privacy and professional UI update (7 Dec 2026)

| # | Issue | Change | Where |
|---|---|---|---|
| 1, 13 | Job suggestions printed letters vertically; dashboard cards looked unstructured | The job list is full width, with one row per role and four tier cells beside it, plus a legend. The learner dashboard is organised in sections: Overview (four stat tiles), Progress, Assessments and goal, Career, Profile and sharing, Classes and achievements. Cards are flat with 1 px borders and neutral icons. Tabs on the teacher, recruiter, admin and classes pages use one underline tab style (`.tabbar` / `.tab`). Radii and weights are consistent, and translucent or highlighted panels were replaced by solid ones | `index.css`, `learner/Dashboard.jsx`, `JobMatches.jsx`, `LevelPath.jsx`, `LearnerInsights.jsx`, `portal/*`, `admin/*` |
| 2 | No Home option; pages did not lead back | **Home** is the first menu item for every role. Pages show breadcrumbs (Home › …), including reports and the recruiter's candidate view. The user menu links to the website, and the app footer links to About, Contact, Privacy and Terms | `components/AppShell.jsx` (`Breadcrumbs`, `PageHeader`), `reports/SessionReport.jsx`, `portal/CandidateEvaluationView.jsx` |
| 3 | No About / Contact page | Public `/about` and `/contact` pages are linked from the site menu and footer. Contact messages are stored encrypted, protected by a hidden robot field and a limit of 5 per hour, and read in Admin › Feedback › Contact messages | `features/site/About.jsx`, `Contact.jsx`, portal `site_routes.py` |
| 4 | Show-password icon sometimes missing | One `PasswordInput` is used on every password field. Its toggle is always rendered, and the browser's own reveal icon is hidden | `components/PasswordField.jsx`, `auth/Login.jsx`, `ForgotPassword.jsx`, `Register.jsx` |
| 5 | Entering the code sometimes did not move on | A new `CodeInput` accepts pasted codes and strips spaces, so a complete code submits itself. Learners' codes are checked by `/api/auth/check-otp` before the last step, and the code is used up only when the account is created. The reason is shown when a code is wrong, expired or missing. A resend button with a 60 s countdown was added | identity `auth_routes.py`, `auth/Register.jsx`, `ForgotPassword.jsx` |
| 6 | LinkedIn said the profile link was invalid | Links are built on `PUBLIC_WEB_URL`. LinkedIn accepts only public addresses, so the "Add to LinkedIn" button appears once the address is public. Until then, learners see an explanation. To set the address: `hosting/set_public_url.ps1 https://…` | portal `site_routes.py`, `utils/publicUrl.js`, `learner/CareerProfile.jsx`, `EvidenceSharing.jsx` |
| 7 | "Organisation" | Shown as "Organization" everywhere. The internal JSON key `organisation` is unchanged | identity, portal, client text |
| 8, 9 | LinkedIn profile and CV for recruiters; links re-created again and again | **Settings › Career profile** has three parts: one permanent profile link with Copy and Open buttons; the learner's LinkedIn address; and the CV (PDF or Word up to 5 MB, stored encrypted; upload, replace, download, delete). The recruiter's candidate view shows the candidate's name, a LinkedIn button and View/Download CV, always for the latest version | portal `cv_routes.py`, `recruiter_routes.py`; identity `linkedin_url`; `CareerProfile.jsx`, `CandidateEvaluationView.jsx` |
| 10 | Wording said results are "not official / not IELTS" | Results are described as assessed against the published CEFR and IELTS Speaking descriptors, with teacher review available. This appears in the interface, PDFs, credentials and API notices. The Terms keep one line saying Linguify is independent of the IELTS test partners and that its credentials are Linguify credentials | `i18n/site.*`, `legal/LegalPage.jsx`, assessment `assessor_agent.py`, learning `credentials.py`, `report_pdf.py`, portal `screening_routes.py` |
| 11 | Plans in demo mode without limits | `PILOT_NO_LIMITS=true`: plans, prices and the Upgrade button are shown as before, with a "Pilot: unlimited" badge, and nothing is blocked; usage is still counted. To end the pilot, set it to `false` | portal `billing/entitlements.py`, `billing/PlanCard.jsx` |
| 12 | "Sent for review" message, teacher classes and chat looked highlighted or transparent | The review request and the review result are structured cards in the chat. The share prompt is a white panel. The teacher's class list is a bordered list with the selected row marked, and status badges use the shared badge styles | `learner/ShareForReview.jsx`, `components/chat/Conversations.jsx`, `portal/PortalDashboard.jsx`, `TeacherReviews.jsx` |
| 14 | Prices only in LKR | LKR/USD switch on Pricing, chosen from the user's country or timezone. USD prices are LKR 300 = USD 1 (set in `plans.py`), and checkout is charged in the chosen currency through PayHere. Admin totals convert USD to LKR | portal `billing/plans.py`, `routes.py`, `payhere.py`; `billing/Pricing.jsx`; `admin/PaymentsTab.jsx` |
| 15 | Administrator could see reports and correct AI scores; private messages readable | The admin review queue was removed; reviewing is for teachers whom learners send a report to. The admin user page shows activity only (counts and dates), and class rosters show no levels. Messages, enquiries, replies, review notes, contact messages and CVs are encrypted at rest (`DATA_ENCRYPTION_KEY`). The admin sees conversation metadata only. A participant can report a message; the admin can then open only that message, and the opening is logged. The design and the reasoning (PDPA No. 9 of 2022, GDPR Art. 5/25/32, why not end-to-end) are in `hosting/ADMIN_PRIVACY.md` | portal `services/crypto.py`, `admin_routes.py`, `classroom_routes.py`; `admin/*`; `chat/Conversations.jsx` |
| 16 | Recruiters showed a CEFR pathway; teachers could not choose | The pathway is shown only for learners. Teachers choose CEFR, IELTS or both when they register, and can change it in Settings or the admin can | identity `teaching_pathways`; `auth/Register.jsx`, `settings/Settings.jsx`, `admin/UsersTab.jsx`, `UserDetail.jsx` |
| 17 | Recruiter asked to verify, but the admin was not told | Submitting organization or institution details notifies every administrator. The admin overview has a "Needs your attention" strip (accounts to approve, organizations to verify, reported messages, contact messages) and a Users filter "Awaiting verification". **Approve and verify** activates the account and verifies the organization in one step; the recruiter is notified and gets every feature. The recruiter's banner says the details are with an administrator | identity `auth_routes.py` (`notify_admins`); `admin/OverviewTab.jsx`, `UsersTab.jsx`, `UserDetail.jsx`; `portal/RecruiterHub.jsx` |

**Also:** `hosting/make_env.py` now keeps a deployment's own settings, so re-running it cannot remove the encryption key. These include `DATA_ENCRYPTION_KEY`, `PUBLIC_WEB_URL`, `PILOT_NO_LIMITS`, the mail settings and the PayHere settings.

**Tests:** these were run against the running system, using temporary `@linguify.test` accounts that are removed afterwards:

| Test | Result |
|---|---|
| `tools/qa/site_test.py` (new: CV, LinkedIn, codes, verification, contact, pilot, currencies, message reports, content-blind admin) | 32/32 |
| `classroom_test.py` | 32/32 |
| `admin_test.py` (updated for the content-blind admin) | 38/38 |
| `account_test.py` | 40/40 |
| `recruiter_flow_test.py` | 53/53 |

## Navigation, live workflow and recruiter–learner sync (8 Dec 2026)

| Issue | Change | Where |
|---|---|---|
| Moving between features was hard; after an action you had to go back page by page | **Navigation pane for every role**, grouped by area. Every item opens its page, tab or section directly, and the current item is highlighted:<br>• **Learner:** Home, Speaking test, My progress, Jobs and recruiters, Career profile, My classes, Messages, Teacher reviews, Plans, Settings<br>• **Teacher:** Home, Reviews, Messages, Institution, Plans, Settings<br>• **Recruiter:** Home, Applicants, Open to recruiters, Screening tasks, Organization, Plans, Settings<br>• **Admin:** every console section, with counts<br>Tabs are part of the address (`?tab=`) and sections have anchors (`#progress`, `#career`, `#screening`), so links in notifications, the browser's back button and refreshing all land in the right place | `components/AppShell.jsx`, `learner/MyClasses.jsx`, `learner/Dashboard.jsx`, `portal/RecruiterHub.jsx`, `portal/PortalDashboard.jsx`, `admin/AdminDashboard.jsx` |
| Only one user could be signed in per browser | **Each tab has its own sign-in** (sessionStorage): a learner, a teacher and a recruiter can work side by side in tabs of one browser. A new tab starts as the latest sign-in, and signing out of one tab leaves the others signed in. Lists of requests, screening tasks and the pool reload when a tab regains focus or a notification arrives, so actions in another tab appear without reloading | `utils/session.js`, `context/AuthContext.jsx`, `api/apiInstance.js`, `utils/live.js` |
| Admin could not answer contact messages through the system | **Reply** in Admin › Feedback › Contact messages. The answer is e-mailed from the system mailbox (greeting, signed "The Linguify team", original message quoted), stored encrypted with the message, and the message is marked answered | portal `site_routes.py` (`/admin/contact/<id>/reply`), identity `account_routes.py` (`/internal/mail`), `admin/FeedbackTab.jsx` |
| Recruiters searched a different list of jobs (O*NET titles) from the roles suggested to learners | Requirements are chosen from **the same job catalogue** learners see: category, then role, then seniority. The tier's CEFR level is the reference level, and the requirement stores the catalogue role and tier | portal `hub_routes.py`, `models.py`; `portal/RecruiterHub.jsx` |
| Recruiter's suggested roles differed from the learner's | The recruiter sees **the same roles, in the same order, at the same tier** as the learner's dashboard (`job_fit.top_roles` now follows `role_cards`), in the category the learner follows unless the recruiter picks another. Open to recruiters has a **job-category filter** and each candidate's suggested roles and own goal. The candidate view shows the candidate's goal and a category selector | portal `services/job_fit.py`, `hub_routes.py` (`/recruiter/pool?category=`), `recruiter_routes.py`; `RecruiterHub.jsx`, `CandidateEvaluationView.jsx` |
| Screening: no "submitted" message; no decision sent to the learner | When a task is answered in full, the learner is told it was submitted to the organization and the recruiter is told it is ready; each completion is announced once. The recruiter is also told when the candidate starts. After reviewing, the recruiter marks **Matches the role** or **Does not match**, with an optional note; the learner is told in the app and by e-mail, and sees the decision on the dashboard (Jobs and recruiters › Screening tasks) | portal `screening_routes.py` (`/recruiter/screenings/<id>/decision`), `models.py`; `portal/RecruiterWorkplace.jsx`, `learner/PurposeCards.jsx` |

**Start-up script:**
- `hosting/stop_linguify.ps1` now stops only Linguify's own Python processes. After a PC restart Windows reuses process numbers, so before this fix the script tried to close a Windows process (`svchost`) and the start failed.

**Tests:**
- New: `tools/qa/flow_test.py`, 18/18.
- Existing suites: `site_test` 32/32, `recruiter_flow_test` 53/53, `admin_test` 38/38, `classroom_test` 32/32, `account_test` 40/40.

## Public hosting preparation (8 Dec 2026)

| Change | Where |
|---|---|
| The gateway takes the visitor's address from Cloudflare's `CF-Connecting-IP`, trusted only on connections from this PC. Before this, every visitor behind the tunnel looked like 127.0.0.1, so 5 contact messages from anyone blocked everyone for an hour | `hosting/gateway.py` |
| The gateway refuses any `/internal/` path (service-to-service endpoints), in addition to the services' internal key | `hosting/gateway.py` |
| Identity runs with `FLASK_ENV=production`: sign-up codes are never returned to the browser | identity `.env` |
| Backups of MySQL, MongoDB and settings | `hosting/backup_linguify.ps1`, `hosting/backup_mongo.py` |
| Cloudflare Tunnel setup, start at sign-in, watchdog | `hosting/setup_tunnel.ps1`, `hosting/launch_linguify.ps1`, `hosting/watchdog.ps1`; `hosting/HOSTING.md` |

**Tests:** `flow_test` 18/18, `site_test` 32/32, `recruiter_flow_test` 53/53, `account_test` 40/40.

**Pilot went live (8 Dec 2026):**
- Linguify is published with a free Cloudflare Quick Tunnel (`hosting/quick_tunnel.ps1 -Install`), with start at sign-in and a watchdog.
- Tests through the public link: `flow_test` 18/18, `site_test` 32/32, `e2e_test` 93/93 (real Whisper and Gemini).
- `e2e_test.py`: two checks were updated to the documented behaviour, namely the pronunciation estimate shown beside the three criteria (not counted in the overall score by default) and the reworded job-model note.
- The watchdog's PowerShell window flashed every 5 minutes. All scheduled tasks now start through `hosting/run_hidden.vbs`, which opens no window. The Quick Tunnel is switched off, and the watchdog is disabled until the permanent domain is set up.

**Pilot link and load test (9 Dec 2026):**
- The free Quick Tunnel was restarted with the hidden watchdog.
- New `tools/qa/load_test.py`: several learners submit a speaking answer at the same moment through the public link.

| Learners submitting at once | Waiting time | Scored |
|---|---|---|
| 1 | 69 s | 1 of 1 |
| 4 | 84–123 s | 4 of 4 |

- Cloudflare did not cut off any of the requests over 100 seconds.
- The web app waits up to 5 minutes for scoring and 2 minutes for a new task.
- The temporary accounts and sessions were removed.

**Join requests (11 Dec 2026):** a learner can ask a teacher they know to add them to a class.
- Learner, **My classes › Ask a teacher**: enter the teacher's exact e-mail or @username (no partial search, so the list of teachers cannot be browsed; at most 20 searches an hour). The learner sees the teacher's name, institution, verified badge and class names, but never the class codes, so the teacher's approval cannot be skipped. An optional note can be added. At most 5 open requests; after a decline, the same class can be asked again after 7 days.
- Teacher, **Portal › Classes**: a "Requests to join your classes" panel with Approve / Decline. Approving enrols the learner exactly as a class code does. Both sides get a notice in the bell.
- Joining with a class code and e-mail invitations work as before.
- Code: portal `ClassJoinRequest` (table `class_join_requests`), `classroom_routes.py` (`/teachers/find`, `/join-requests`); identity `internal/find-teacher`, `internal/enroll` (service-to-service only); web `features/learner/JoinRequests.jsx`; texts in English, Sinhala and Tamil.
- Tests: `tools/qa/join_request_test.py` 19 of 19; `classroom_test.py` 32 of 32.
