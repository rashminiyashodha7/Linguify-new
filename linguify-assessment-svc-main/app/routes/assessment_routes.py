from flask import Blueprint, request, jsonify
import os
import uuid
import requests
from concurrent.futures import ThreadPoolExecutor
from werkzeug.utils import secure_filename
from app.services.transcription_service import TranscriptionService, intelligibility_indicator
from app.services.syntax_agent import SyntaxAgent
from app.services.assessor_agent import AssessorAgent
from app.services.validation_agent import ValidationAgent # <--- Import validation agent
from app.services import coaching_agent
from app.services import rule_metrics
from app.services import pronunciation as pron
from app.services.llm import looks_like_injection
from app.utils.auth_check import validate_token, internal_or_roles, internal_headers

assessment_bp = Blueprint('assessment', __name__)
transcriber = TranscriptionService()
validator = ValidationAgent() # <--- Instantiate validator
syntax_agent = SyntaxAgent()
assessor = AssessorAgent()
ORCHESTRATOR_SVC = os.getenv("ORCHESTRATOR_SVC_URL", "http://127.0.0.1:5002")
IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")
UPLOADS = os.getenv("UPLOAD_FOLDER", "./uploads")
os.makedirs(UPLOADS, exist_ok=True)
PARTS = ("part_1", "part_2", "part_3")


def _session_task(session_id, user_id, part):
    """Fix (S2): the question comes from the server's own session record, which also proves that the
    session belongs to this learner. Returns (task, error response)."""
    try:
        res = requests.get(f"{ORCHESTRATOR_SVC}/internal/session/{session_id}/task", timeout=10,
                           params={"part": part, "user_id": user_id}, headers=internal_headers())
    except requests.RequestException:
        return None, (jsonify({"error": "Session service unavailable, please try again shortly"}), 503)
    if res.status_code != 200:
        return None, (jsonify({"error": "This answer does not belong to an open assessment of yours."}), 404)
    task = res.json()
    if task.get("status") != "IN_PROGRESS":
        return None, (jsonify({"error": "This assessment has already been completed."}), 409)
    return task, None


@assessment_bp.route('/submit', methods=['POST'])
@validate_token
def submit_audio():
    if 'audio' not in request.files:
        return jsonify({"error": "No audio file uploaded"}), 400

    audio_file = request.files['audio']
    session_id = request.form.get('session_id', '')
    part = request.form.get('part')
    if part not in PARTS or not session_id:
        return jsonify({"error": "session_id and a valid part are required"}), 400

    user_id = request.user.get('user_id')
    pathway = request.user.get('pathway')

    task, error = _session_task(session_id, user_id, part)
    if error:
        return error
    question = task["question"]  # the browser's copy of the question is no longer trusted

    # 1. Save File (a random suffix keeps two uploads from one user apart)
    filename = secure_filename(f"{user_id}_{uuid.uuid4().hex[:8]}_{audio_file.filename}")
    file_path = os.path.join(UPLOADS, filename)
    audio_file.save(file_path)

    try:
        # 2. Transcription (Whisper), with word timings and confidences
        heard = transcriber.transcribe_detailed(file_path, context=question)
        transcript = heard["text"]

        # 3. Validation guardrail and syntax analysis run side by side (the syntax result is
        #    discarded when the answer is rejected)
        with ThreadPoolExecutor(max_workers=2) as pool:
            v_future = pool.submit(validator.validate_submission, transcript, question)
            s_future = pool.submit(syntax_agent.analyze, transcript)
            validation_result = v_future.result()
            syntax_report = s_future.result()

        if not validation_result.get("is_english", True):
            return jsonify({
                "error": "Non-English language detected. Your answer must be in English. Test terminated for this response."
            }), 422

        if not validation_result.get("is_relevant", True):
            return jsonify({
                "error": "Your answer was not related to the topic or lacked coherent English speech. Test terminated for this response."
            }), 422

        flags = []
        if not validation_result.get("verified", True):
            flags.append("validation_unverified")
        if looks_like_injection(transcript):
            flags.append("possible_injection")

        # 4. Rule-based measures (thesis Section 3.6.2)
        metrics = rule_metrics.compute(transcript, heard["words"], part)
        intelligibility = intelligibility_indicator(heard["words"])
        cap = rule_metrics.score_cap(metrics, pathway)
        pronunciation = pron.assess(heard["words"], metrics, pathway, score_cap=cap)

        # 5. Final Assessment & Sync: the assessor sees the question, transcript, metrics and descriptors.
        #    The coaching agent (verified corrections, model answer, vocabulary) runs beside it and is stored
        #    with the answer; it does not change the score.
        with ThreadPoolExecutor(max_workers=1) as cpool:
            c_future = cpool.submit(coaching_agent.coach, transcript, heard["words"], question, part, pathway,
                                    task.get("target_level"), task.get("track"))
            final_report = assessor.synthesize(
                syntax_report, pathway, user_id, session_id, transcript=transcript, question=question,
                metrics=metrics, part=part, score_cap=cap, extra_flags=flags, pronunciation=pronunciation,
                evidence={"asr_model": heard["asr_model"], "asr_prompt": heard.get("asr_prompt"),
                          "question_source": task.get("source"),
                          "target_level": task.get("target_level"), "level_policy": task.get("level_policy"),
                          "question_levels": task.get("question_levels"), "intelligibility": intelligibility,
                          "track": task.get("track") or "general", "audience": task.get("audience"),
                          "competencies": task.get("competencies"), "screening_id": task.get("screening_id"),
                          "pronunciation": pronunciation,
                          "coaching_version": coaching_agent.COACHING_VERSION},
                coaching=c_future)
        final_report["metrics"] = metrics
        final_report["intelligibility"] = intelligibility

        if part == "part_3" and final_report.get("scored"):
            try:
                requests.post(f"{ORCHESTRATOR_SVC}/internal/session/{session_id}/complete", timeout=10,
                              headers=internal_headers())
            except requests.RequestException as e:
                print(f"Could not close session {session_id}: {e}")

        return jsonify({
            "status": "completed",
            "transcript": transcript,
            "question": question,
            "analysis": final_report,
            "session_id": session_id
        }), 200

    finally:
        if os.path.exists(file_path):
            os.remove(file_path)

# Called by the portal service, and by the recruiter's candidate view in the browser (D02)
@assessment_bp.route('/user/<user_id>/summary', methods=['GET'])
@internal_or_roles('Recruiter', 'Teacher')
def get_user_summary(user_id):
    # A recruiter may only see learners who chose to be visible to recruiters (S9)
    caller = getattr(request, "user", None)
    if caller and caller.get("role") == "Recruiter":
        try:
            res = requests.get(f"{IDENTITY_SVC}/api/auth/user/{user_id}", timeout=10, headers=internal_headers())
            visible = res.status_code == 200 and res.json().get("recruiter_visible") is True
        except requests.RequestException:
            visible = False
        if not visible:
            return jsonify({"message": "Not found"}), 404
    summary = assessor.get_user_summary(user_id)
    return jsonify(summary), 200
