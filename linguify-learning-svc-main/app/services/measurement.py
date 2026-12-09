"""Measurement error of Linguify scores (standard error of measurement, SEM), for decisions that state their
uncertainty (AERA/APA/NCME Standards 2014, ch. 2: report the precision of scores used for decisions).

Test-retest estimate. For two sessions of the same learner close in time, x1 - x2 = (t1 - t2) + (e1 - e2). With
little true change in a short interval, the SD of the differences divided by sqrt(2) estimates the error SD of
one score. The SD (not the root mean square) is used, so a steady average gain between sessions does not count
as error.
  - session SEM: consecutive general sessions of one learner at most PAIR_DAYS days apart;
  - answer SEM: the same part (Part 1, 2 or 3) in those two sessions, the unit of the workplace scales.
Until MIN_PAIRS pairs exist the provisional values in DEFAULTS are used, and the result says so ("source"). The
defaults are half an IELTS band per session and three quarters of a band per answer (about 7 and 10 points on
the 0-100 scale), in line with the run-to-run spread of the assessor and the half-band reporting unit; they are
to be replaced by the estimate (tools/research/consistency_test.py, E2 of the recruiter study).
"""
import math
import time
from collections import defaultdict

from app.services import analytics_service as an
from app.services import workplace as wpl

PAIR_DAYS = 30
MIN_PAIRS = 30
CACHE_SECONDS = 3600
DEFAULTS = {"IELTS": {"session": 0.5, "answer": 0.75}, "CEFR": {"session": 7.0, "answer": 10.0}}

_cache = {"at": 0.0, "value": None}


def _sd(xs):
    if len(xs) < 2:
        return None
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def estimate(records):
    """SEM per scale (IELTS, CEFR) from every learner's general records."""
    by_user = defaultdict(list)
    for r in records:
        by_user[r.user_id].append(r)
    diffs = {"IELTS": {"session": [], "answer": []}, "CEFR": {"session": [], "answer": []}}
    for rs in by_user.values():
        sessions = an.sessions_of(wpl.split(rs)[0])
        for a, b in zip(sessions, sessions[1:]):
            scale = "IELTS" if an.is_ielts(b["pathway"]) else "CEFR"
            if a["pathway"] != b["pathway"] or (b["date"] - a["date"]).days > PAIR_DAYS:
                continue
            diffs[scale]["session"].append(b["raw"] - a["raw"])
            pa = {p.part: p.effective_score for p in a["parts"] if p.part}
            for p in b["parts"]:
                if p.part in pa:
                    diffs[scale]["answer"].append(p.effective_score - pa[p.part])
    out = {}
    for scale, kinds in diffs.items():
        out[scale] = {}
        for kind, ds in kinds.items():
            sd = _sd(ds)
            if sd is not None and len(ds) >= MIN_PAIRS:
                out[scale][kind] = {"sem": round(sd / math.sqrt(2), 3), "pairs": len(ds), "source": "estimated"}
            else:
                out[scale][kind] = {"sem": DEFAULTS[scale][kind], "pairs": len(ds), "source": "provisional default"}
    out["method"] = (f"test-retest: SD of the difference between consecutive sessions at most {PAIR_DAYS} days apart "
                     f"/ sqrt(2); provisional defaults until {MIN_PAIRS} pairs")
    return out


def get(query_all):
    """The cached estimate; query_all() loads the records when the cache is older than CACHE_SECONDS."""
    if _cache["value"] is None or time.time() - _cache["at"] > CACHE_SECONDS:
        _cache["value"] = estimate(query_all())
        _cache["at"] = time.time()
    return _cache["value"]
