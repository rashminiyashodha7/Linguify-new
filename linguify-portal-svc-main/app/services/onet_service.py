"""Occupational speaking demand from O*NET 30.2 (thesis Section 3.6.4, Tables 8 and 18).

data/onet/occupations.csv   894 occupations: SOC major group (job field), required CEFR speaking level,
                            minimum IELTS speaking band, Oral Communication Demand Index (OCDI, Eq. 3.7)
data/onet/job_titles.csv    49,643 job titles linked to those occupations

O*NET data are used under the database's CC BY 4.0 licence (National Center for O*NET Development).
The level anchors are provisional (Section 3.6.4.1). Nothing here uses demographic data.
"""
import csv
import os
import re

DATA_DIR = os.getenv("ONET_DIR", os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "onet"))
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
# lower bound of each level on the IELTS band scale (Table 8); A1 has no published band, so 2.0 is used
MIN_BAND = {"A1": 2.0, "A2": 3.0, "B1": 4.0, "B2": 5.5, "C1": 7.0, "C2": 8.5}
ATTRIBUTION = "O*NET 30.2 Database, U.S. Department of Labor/ETA, used under the CC BY 4.0 licence."

_occupations, _titles, _by_code = [], [], {}


def _load():
    if _occupations:
        return
    try:
        with open(os.path.join(DATA_DIR, "occupations.csv"), encoding="utf-8") as f:
            for r in csv.DictReader(f):
                occ = {"code": r["onet_soc_code"], "occupation": r["occupation"], "field": r["soc_major_group"],
                       "job_zone": r.get("job_zone"), "required_level": r["required_cefr_speaking"],
                       "min_band": float(r["min_ielts_speaking"]), "ocdi": float(r["ocdi"]),
                       "description": r.get("description", "")}
                _occupations.append(occ)
                _by_code[occ["code"]] = occ
        with open(os.path.join(DATA_DIR, "job_titles.csv"), encoding="utf-8") as f:
            for r in csv.DictReader(f):
                _titles.append((r["job_title"], r["job_title"].lower(), r["onet_soc_code"]))
    except OSError as e:
        print(f"[onet] dataset not available: {e}")


def available():
    _load()
    return bool(_occupations)


def fields():
    _load()
    counts = {}
    for o in _occupations:
        counts[o["field"]] = counts.get(o["field"], 0) + 1
    return [{"field": f, "occupations": n} for f, n in sorted(counts.items())]


def _public(o, extra=None):
    out = {k: o[k] for k in ("code", "occupation", "field", "required_level", "min_band", "ocdi")}
    return {**out, **(extra or {})}


def search_titles(query, limit=12):
    """Job titles containing the query (prefix matches first), each with its occupation's speaking requirement."""
    _load()
    q = (query or "").strip().lower()
    if len(q) < 2:
        return []
    starts, contains, seen = [], [], set()
    for title, low, code in _titles:
        if q in low and (title, code) not in seen:
            seen.add((title, code))
            (starts if low.startswith(q) else contains).append((title, code))
            if len(starts) >= limit:
                break
    out = []
    for title, code in (starts + contains)[:limit]:
        occ = _by_code.get(code)
        if occ:
            out.append(_public(occ, {"title": title}))
    return out


def requirement_for(role_title):
    """The O*NET speaking requirement of a role title (exact title first, then the occupation name)."""
    _load()
    q = (role_title or "").strip().lower()
    if not q:
        return None
    for title, low, code in _titles:
        if low == q and code in _by_code:
            return _public(_by_code[code], {"title": title})
    for o in _occupations:
        if o["occupation"].lower() == q:
            return _public(o, {"title": o["occupation"]})
    return None


def recommend(level, field=None, limit=8):
    """Thesis Section 3.6.4.3: roles in the field whose required level is at or below the learner's verified
    level, ranked by speaking demand (OCDI), and roles one level higher as development targets."""
    _load()
    if level not in LEVELS:
        return {"fit": [], "stretch": []}
    idx = LEVELS.index(level)
    pool = [o for o in _occupations if not field or o["field"] == field]
    fit = sorted((o for o in pool if LEVELS.index(o["required_level"]) <= idx), key=lambda o: -o["ocdi"])
    nxt = LEVELS[idx + 1] if idx + 1 < len(LEVELS) else None
    stretch = sorted((o for o in pool if o["required_level"] == nxt), key=lambda o: -o["ocdi"]) if nxt else []
    return {"fit": [_public(o) for o in fit[:limit]], "stretch": [_public(o) for o in stretch[:max(3, limit // 2)]],
            "fit_total": len(fit), "field_total": len(pool), "next_level": nxt}


def candidate_band(pathway, score):
    """The candidate's verified band b_c. IELTS pathway: the band itself. CEFR pathway: the lower band of the
    candidate's CEFR level (Table 8), because a 0-100 score is never converted directly into a band."""
    if score is None:
        return None, None
    score = float(score)
    if "IELTS" in str(pathway).upper():
        cuts = ((8.5, "C2"), (7.0, "C1"), (5.5, "B2"), (4.0, "B1"), (3.0, "A2"))
        level = next((lv for cut, lv in cuts if score >= cut), "A1")
        return round(score, 1), level
    cuts = ((85, "C2"), (70, "C1"), (55, "B2"), (40, "B1"), (20, "A2"))
    level = next((lv for cut, lv in cuts if score >= cut), "A1")
    return MIN_BAND[level], level


def suitability(pathway, score, required_level="B2", criteria=None, required_band=None):
    """Thesis Eq. 3.8: S = 100 * min(1, b_c / b_r), gap = max(0, b_r - b_c), shown with a category because bands
    are ordinal. b_r is the role's minimum IELTS speaking band (O*NET), or the lower band of its required CEFR
    level. The system makes no hiring recommendation."""
    if score is None:
        return None
    required_level = required_level if required_level in LEVELS else "B2"
    br = float(required_band) if required_band else MIN_BAND[required_level]
    bc, level = candidate_band(pathway, score)
    value = round(100 * min(1.0, bc / br), 1) if br else 100.0
    gap = round(max(0.0, br - bc), 1)
    verdict = "Meets requirement" if gap == 0 else "Within 0.5 band" if gap <= 0.5 else "Below requirement"
    weakest = min(criteria, key=criteria.get) if isinstance(criteria, dict) and criteria else None
    return {"score": value, "verdict": verdict, "candidate_level": level, "required_level": required_level,
            "candidate_band": bc, "required_band": br, "band_gap": gap,
            "level_gap": LEVELS.index(level) - LEVELS.index(required_level),
            "band_is_level_equivalent": "IELTS" not in str(pathway).upper(),
            "weakest_criterion": weakest,
            "method": "S = 100 x min(1, candidate band / required band); gap = required band - candidate band "
                      "(thesis Eq. 3.8). CEFR-pathway candidates use the lower band of their level."}
