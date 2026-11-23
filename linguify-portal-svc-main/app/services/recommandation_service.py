import os
import pickle
import warnings
import numpy as np

MODEL_DIR = os.path.join(os.path.dirname(__file__), '../ml_models')
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]

# Load models and encoder safely on startup
try:
    cefr_model = pickle.load(open(os.path.join(MODEL_DIR, 'cefr_job_model_extended.pkl'), 'rb'))
    cefr_encoder = pickle.load(open(os.path.join(MODEL_DIR, 'cefr_encoder_extended.pkl'), 'rb'))
    ielts_model = pickle.load(open(os.path.join(MODEL_DIR, 'ielts_job_model_extended.pkl'), 'rb'))
except Exception as e:
    print(f"⚠️ Warning: Could not load ML model artifacts: {e}")
    cefr_model, cefr_encoder, ielts_model = None, None, None

MODEL_NOTE = ("Exploratory: a logistic-regression model trained on 34 IT occupations, using only the speaking "
              "level as input. The percentages compare these occupations with each other; they are not the "
              "chance of being hired.")


def candidate_level(pathway, score):
    """CEFR level and a continuous position (A1 = 1 ... C2 = 6) from a band or 0-100 score (thesis Table 3.4)."""
    score = float(score)
    if 'IELTS' in str(pathway).upper():
        cuts = [(3.0, 2), (4.0, 3), (5.5, 4), (7.0, 5), (8.5, 6)]
        lower_bounds = [0, 3.0, 4.0, 5.5, 7.0, 8.5, 9.0]
    else:
        cuts = [(20, 2), (40, 3), (55, 4), (70, 5), (85, 6)]
        lower_bounds = [0, 20, 40, 55, 70, 85, 100]
    idx = 1
    for cut, i in cuts:
        if score >= cut:
            idx = i
    lo, hi = lower_bounds[idx - 1], lower_bounds[idx]
    position = idx + min(0.99, (score - lo) / (hi - lo)) if hi > lo else float(idx)
    return LEVELS[idx - 1], round(position, 2)


def suitability(pathway, score, required_level="B2", criteria=None):
    """Transparent suitability score (thesis 3.6.4.2): how far the candidate's recent level is from the level a
    role requires. 100 = meets or exceeds; each CEFR level below the requirement removes 35 points. The weakest
    criterion is reported so the recruiter sees what the gap consists of."""
    if score is None:
        return None
    level, position = candidate_level(pathway, score)
    required = LEVELS.index(required_level) + 1 if required_level in LEVELS else 4
    gap = round(position - required, 2)
    value = 100.0 if gap >= 0 else max(0.0, round(100 + 35 * gap, 1))
    weakest = min(criteria, key=criteria.get) if isinstance(criteria, dict) and criteria else None
    verdict = "Meets requirement" if gap >= 0 else "Close to requirement" if gap > -1 else "Below requirement"
    return {"score": value, "verdict": verdict, "candidate_level": level, "required_level": LEVELS[required - 1],
            "level_gap": gap, "weakest_criterion": weakest,
            "method": "100 if the candidate's level meets the requirement, minus 35 points per CEFR level below it"}


def predict_top_occupations(pathway, overall_score, grade_label):
    """
    Predicts the top 3 occupations of the exploratory model. Returns (jobs, note).
    """
    if not cefr_model or not ielts_model or not cefr_encoder or overall_score is None:
        return [], "No recommendation: the model or the candidate's score is not available."

    pathway_str = str(pathway or 'CEFR').upper()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if 'IELTS' in pathway_str:
                # IELTS model expects numeric score (float band, e.g., 7.5)
                probs = ielts_model.predict_proba([[float(overall_score)]])[0]
                classes = ielts_model.classes_
            else:
                level = str(grade_label or '').upper()[:2]
                known = list(cefr_encoder.categories_[0])
                if level not in known:
                    # the encoder only saw these levels in training; anything else would be a guess
                    return [], f"No recommendation: the model was trained on levels {', '.join(known)} only."
                probs = cefr_model.predict_proba(cefr_encoder.transform([[level]]))[0]
                classes = cefr_model.classes_
    except Exception as e:
        print(f"Prediction error: {e}")
        return [], "No recommendation: the model could not process this profile."

    top_indices = np.argsort(probs)[::-1][:3]
    return [{"occupation": str(classes[i]), "relative_likelihood": round(float(probs[i]) * 100, 1)}
            for i in top_indices], MODEL_NOTE
