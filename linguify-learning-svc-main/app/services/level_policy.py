"""Learner level model and question-level policy (placement, step-by-step progression, regression).

Pure functions over the stored session records, with no database or network access, so every decision can be
replayed, unit-tested (tools/research/test_level_policy.py) and simulated against known noise
(tools/research/progression_simulation.py).

1. Placement. A learner with no assessment gets a mixed-level Part 1 staircase (one research-bank question
   each at A2, B1, B2 and C1, easiest first). Part 2 is then aimed at the level the Part 1 answer showed, and
   Part 3 at the level of Parts 1-2 together. The level of that first session is the placement level.
2. Working level. The level the questions are aimed at. It moves by at most one step per assessment, and
   decisions use the mean of the last WINDOW sessions (two by default; its noise is 1/sqrt(2) of one
   session's):
     up    when the mean of the last WINDOW sessions reaches the next level's cut point (the learner has shown
           the next level twice on average);
     down  when that mean falls more than HYSTERESIS below the working level's cut point, or at once when one
           session falls below the working level and below the earlier sessions by more than CHANGE
           (a clear drop).
   The margin between the up and down conditions is hysteresis: a learner who sits on a cut point is not
   moved up and down by noise. progression_simulation.py measures the false-move and detection rates.
3. Trend: placed, rising, stable, dropping, recovering: the latest session against the mean of the up-to-three
   sessions before it. A change smaller than CHANGE is treated as noise.
4. Regression analysis: when a learner drops, each criterion and each fluency measure of the latest session
   is compared with the earlier sessions, so the roadmap and the next questions target what got worse.
"""
import math
import os
from statistics import mean

POLICY_VERSION = "level-policy-2026.11"
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
CUTS = {"IELTS": [0.0, 3.0, 4.0, 5.5, 7.0, 8.5, 9.0], "CEFR": [0.0, 20.0, 40.0, 55.0, 70.0, 85.0, 100.0]}
# The thresholds follow from one figure, the noise SD of a session score in IELTS bands (CEFR: x10). The
# default 0.30 is the scorer noise E2 measured (Section 8.4.3, three-run median, mid band); set
# LEVEL_NOISE_SD to the session-to-session SD the test-retest study measures. calibrate() derives:
#   CHANGE      2 SDs of the difference between one session and the mean of three (sd * sqrt(4/3) * 2)
#   HYSTERESIS  1.4 SDs of a two-session mean (sd * sqrt(2)), at most 0.5 band so a level can still be left
#   WINDOW      sessions averaged for a level decision, so that their mean has an SD of 0.25 band or less
# all rounded up to quarter bands. At 0.30: CHANGE 0.75, HYSTERESIS 0.5, WINDOW 2.
CHANGE, HYSTERESIS, CRITERION_CHANGE, WINDOW, NOISE_SD = {}, {}, {}, 2, None


def calibrate(sd_ielts):
    global CHANGE, HYSTERESIS, CRITERION_CHANGE, WINDOW, NOISE_SD
    q = lambda x: math.ceil(x * 4 - 1e-9) / 4  # noqa: E731
    change = q(2 * sd_ielts * math.sqrt(4 / 3))
    hyst = min(0.5, q(sd_ielts * math.sqrt(2)))
    NOISE_SD = sd_ielts
    CHANGE = {"IELTS": change, "CEFR": change * 10}
    HYSTERESIS = {"IELTS": hyst, "CEFR": hyst * 10}
    CRITERION_CHANGE = dict(CHANGE)  # a criterion counted as declined / improved
    WINDOW = max(2, min(4, math.ceil((sd_ielts / 0.25) ** 2 - 1e-9)))


calibrate(float(os.getenv("LEVEL_NOISE_SD", "0.3")))
MASTERY_POSITION = 0.5  # upper half of the level band: Part 3 is then aimed one step higher (stretch)
PLACEMENT_STAIRCASE = ["A2", "B1", "B2", "C1"]
CRITERIA = ("fluency_coherence", "lexical_resource", "grammar")
# fluency measures and the direction that is better (+1 higher is better, -1 lower is better)
METRICS = {"speech_rate_wpm": 1, "articulation_rate_wpm": 1, "pauses_per_minute": -1, "mean_pause_s": -1,
           "fillers_per_minute": -1, "mtld": 1, "word_count": 1, "length_fit": 1}
METRIC_CHANGE = 0.15  # relative change counted as a real difference in a fluency measure


def scale(pathway):
    return "IELTS" if str(pathway or "").upper() == "IELTS" else "CEFR"


def level_index(score, pathway):
    cuts = CUTS[scale(pathway)]
    for i in range(len(LEVELS) - 1, -1, -1):
        if score >= cuts[i]:
            return i
    return 0


def level_of(score, pathway):
    return LEVELS[level_index(score, pathway)]


def position(score, level, pathway):
    """Where a score sits inside a level band: 0 at the level's lower cut, 1 at the next level's cut.
    Below the band it is negative, above it greater than 1."""
    cuts = CUTS[scale(pathway)]
    i = LEVELS.index(level)
    return (score - cuts[i]) / (cuts[i + 1] - cuts[i])


def step(level, k):
    return LEVELS[max(0, min(len(LEVELS) - 1, LEVELS.index(level) + k))]


def _r(x, pathway):
    return None if x is None else round(x, 2 if scale(pathway) == "IELTS" else 1)


def compare(latest, earlier, pathway):
    """Criterion and fluency-measure changes of the latest session against the mean of earlier sessions.
    Returns {"criteria": [...], "metrics": [...], "declined": [...], "improved": [...]}; each item has the
    earlier and latest value, the change and whether it is beyond noise."""
    out = {"criteria": [], "metrics": [], "declined": [], "improved": [], "against_sessions": len(earlier)}
    if not earlier:
        return out
    thr = CRITERION_CHANGE[scale(pathway)]
    for c in CRITERIA:
        before = [s["criteria"][c] for s in earlier if isinstance(s.get("criteria", {}).get(c), (int, float))]
        now = (latest.get("criteria") or {}).get(c)
        if not before or not isinstance(now, (int, float)):
            continue
        b = mean(before)
        d = now - b
        item = {"name": c, "kind": "criterion", "before": _r(b, pathway), "latest": _r(now, pathway),
                "change": _r(d, pathway), "beyond_noise": abs(d) >= thr}
        out["criteria"].append(item)
        if d <= -thr:
            out["declined"].append(item)
        elif d >= thr:
            out["improved"].append(item)
    for m, better in METRICS.items():
        before = [s["metrics"][m] for s in earlier if isinstance((s.get("metrics") or {}).get(m), (int, float))]
        now = (latest.get("metrics") or {}).get(m)
        if not before or not isinstance(now, (int, float)):
            continue
        b = mean(before)
        rel = (now - b) / b if b else 0.0
        item = {"name": m, "kind": "metric", "before": round(b, 2), "latest": round(now, 2),
                "relative_change": round(rel, 3), "beyond_noise": abs(rel) >= METRIC_CHANGE}
        out["metrics"].append(item)
        if rel * better <= -METRIC_CHANGE:
            out["declined"].append(item)
        elif rel * better >= METRIC_CHANGE:
            out["improved"].append(item)
    return out


def replay(sessions, pathway):
    """Replays the policy over the sessions (oldest first). Each session is a dict with "raw" (the session
    mean score), "criteria" and optionally "metrics", "session_id", "date". Returns the per-session history
    and the level events, and the working level the next assessment is aimed at."""
    thr, hyst = CHANGE[scale(pathway)], HYSTERESIS[scale(pathway)]
    cuts = CUTS[scale(pathway)]
    history, events = [], []
    working, peak_working = None, None
    for i, s in enumerate(sessions):
        raw = s["raw"]
        lvl = level_of(raw, pathway)
        prior = [x["raw"] for x in sessions[max(0, i - 3):i]]
        baseline = mean(prior) if prior else None
        delta = raw - baseline if baseline is not None else None
        earlier_peak = max((mean([x["raw"] for x in sessions[max(0, j - 2):j + 1]]) for j in range(i)),
                           default=None)
        before = working
        drop = False
        if i == 0:
            working, trend, why = lvl, "placed", f"placement: the first assessment showed {lvl}"
            events.append({"index": i, "event": "placement", "to": lvl})
        else:
            if delta <= -thr:
                trend = "dropping"
            elif delta >= thr:
                trend = "recovering" if earlier_peak is not None and earlier_peak - baseline >= thr else "rising"
            else:
                trend = "stable"
            w = LEVELS.index(working)
            # a drop is a fall beyond noise that also takes the learner below the level they were working at;
            # a dip inside the level is reported as the trend only, without an alert
            drop = trend == "dropping" and raw < cuts[w]
            recent = [x["raw"] for x in sessions[max(0, i - WINDOW + 1):i + 1]]
            m2 = mean(recent)
            if w < len(LEVELS) - 1 and m2 >= cuts[w + 1]:
                working = step(working, 1)
                why = (f"step up: the last {len(recent)} sessions average {_r(m2, pathway)}, at or above the "
                       f"{LEVELS[w + 1]} cut point ({cuts[w + 1]:g})")
            elif w > 0 and drop:
                working = step(working, -1)
                why = (f"clear drop: this session ({_r(raw, pathway)}, {lvl}) is below {before} and "
                       f"{_r(-delta, pathway)} below the earlier sessions, more than scoring noise, so one step down")
            elif w > 0 and m2 < cuts[w] - hyst:
                working = step(working, -1)
                why = (f"step down: the last {len(recent)} sessions average {_r(m2, pathway)}, more than {hyst:g} below "
                       f"the {before} cut point ({cuts[w]:g})")
            else:
                why = f"consolidate at {working}"
            if drop:
                events.append({"index": i, "event": "drop_detected", "from": before, "to": lvl,
                               "change": _r(delta, pathway)})
            if working != before:
                events.append({"index": i, "event": "level_up" if LEVELS.index(working) > LEVELS.index(before)
                               else "level_down", "from": before, "to": working})
                if peak_working and working == peak_working and any(e["event"] == "level_down" for e in events):
                    events.append({"index": i, "event": "recovered", "to": working})
        if peak_working is None or LEVELS.index(working) > LEVELS.index(peak_working):
            peak_working = working
        history.append({"index": i, "session_id": s.get("session_id"), "date": s.get("date"),
                        "score": _r(raw, pathway), "level": lvl, "trend": trend, "change": _r(delta, pathway),
                        "drop": drop,
                        "working_level_before": before, "working_level_after": working, "decision": why})
    return history, events, working, peak_working


def learner_state(sessions, pathway):
    """The learner's level model: placement, current (mean of the last three), latest, working level, trend,
    the drop analysis and the plan for the next assessment."""
    pathway = pathway or "CEFR"
    base = {"policy_version": POLICY_VERSION, "pathway": pathway, "sessions": len(sessions),
            "thresholds": {"noise_sd_ielts": NOISE_SD, "window": WINDOW,
                           "change": CHANGE[scale(pathway)], "hysteresis": HYSTERESIS[scale(pathway)],
                           "criterion_change": CRITERION_CHANGE[scale(pathway)],
                           "mastery_position": MASTERY_POSITION, "metric_relative_change": METRIC_CHANGE}}
    if not sessions:
        return {**base, "status": "placement", "trend": "new", "working_level": None,
                "next": next_plan(None, pathway)}
    history, events, working, peak = replay(sessions, pathway)
    raws = [s["raw"] for s in sessions]
    current = mean(raws[-3:])
    latest = sessions[-1]
    earlier = sessions[-4:-1]
    comparison = compare(latest, earlier, pathway)
    last = history[-1]
    dropping = last["drop"]
    confirmed = len(raws) >= 3 and all(r <= mean(raws[-5:-2]) - CHANGE[scale(pathway)] for r in raws[-2:])
    state = {
        **base, "status": "active",
        "placement": {"level": history[0]["level"], "score": history[0]["score"],
                      "session_id": history[0]["session_id"], "date": history[0]["date"]},
        "current_level": level_of(current, pathway), "current_score": _r(current, pathway),
        "latest_level": last["level"], "latest_score": last["score"],
        "working_level": working, "peak_level": peak, "trend": last["trend"], "change": last["change"],
        "position_in_level": round(position(raws[-1], working, pathway), 2),
        "drop": {"detected": dropping, "confirmed": bool(dropping and confirmed),
                 "below_peak": LEVELS.index(working) < LEVELS.index(peak),
                 "large": bool(dropping and last["change"] is not None and
                               level_index(raws[-1], pathway) <= LEVELS.index(history[-1]["working_level_before"]) - 2)},
        "comparison": comparison,
        "focus": focus(comparison, latest.get("criteria") or {}),
        "events": events, "history": history,
    }
    state["next"] = next_plan(state, pathway)
    return state


def focus(comparison, criteria):
    """What the next week should work on: the criteria and measures that declined, else the weakest
    criterion."""
    # largest decline first (criteria by points lost, measures by relative change)
    declined = [d["name"] for d in sorted(comparison.get("declined", []),
                                          key=lambda d: d["change"] if d["kind"] == "criterion"
                                          else -abs(d["relative_change"]))]
    crit = [d for d in declined if d in CRITERIA]
    weakest = min(criteria, key=criteria.get) if criteria else None
    return {"criteria": crit or ([weakest] if weakest else []),
            "measures": [d for d in declined if d not in CRITERIA],
            "reason": "declined since earlier sessions" if declined else "weakest criterion"}


def next_plan(state, pathway):
    """The target level of each part of the next assessment (before any in-session adjustment)."""
    if state is None:
        return {"mode": "placement", "targets": {"part_1": "staircase", "part_2": "from Part 1",
                                                  "part_3": "from Parts 1-2"},
                "staircase": PLACEMENT_STAIRCASE,
                "reason": "first assessment: mixed-level Part 1 (A2 to C1), then Parts 2-3 follow the answers"}
    w = state["working_level"]
    if state["drop"]["detected"] or state["drop"]["below_peak"]:
        mode = "recover"
        reason = (f"recover: questions at {w}, focused on what declined; one step up towards "
                  f"{state['peak_level']} when the last {WINDOW} sessions average at the {step(w, 1)} cut point")
        targets = {"part_1": w, "part_2": w, "part_3": w}
    elif state["position_in_level"] >= MASTERY_POSITION and w != LEVELS[-1]:
        mode = "stretch"
        reason = f"stretch: upper half of {w}, so Part 3 is aimed one step higher ({step(w, 1)})"
        targets = {"part_1": w, "part_2": w, "part_3": step(w, 1)}
    else:
        mode = "consolidate"
        reason = f"consolidate: every part at {w}"
        targets = {"part_1": w, "part_2": w, "part_3": w}
    return {"mode": mode, "targets": targets, "reason": reason}


def target_for(state, part, session_scores, pathway):
    """The target level of one part, adjusted to the parts already answered in this session.
    session_scores: {"part_1": score, ...} for the current session. Returns a decision dict for the audit."""
    plan = (state or {}).get("next") or next_plan(None, pathway)
    shown = [session_scores[p] for p in ("part_1", "part_2") if p in session_scores and p < part]
    if plan["mode"] == "placement":
        if part == "part_1":
            return {"target_level": "B1", "staircase": PLACEMENT_STAIRCASE, "mode": "placement",
                    "reason": plan["reason"]}
        if not shown:  # the earlier part could not be read (sync delay): aim at the staircase middle
            return {"target_level": "B1", "mode": "placement", "reason": "placement: earlier parts not stored yet"}
        lvl = level_of(mean(shown), pathway)
        which = "Part 1" if len(shown) == 1 else "Parts 1-2"
        return {"target_level": lvl, "mode": "placement", "reason": f"placement: {which} showed {lvl}",
                "evidence": {"score_this_session": _r(mean(shown), pathway)}}
    target = plan["targets"][part]
    decision = {"target_level": target, "mode": plan["mode"], "reason": plan["reason"],
                "working_level": state["working_level"]}
    if shown and part != "part_1":
        so_far = level_of(mean(shown), pathway)
        gap = LEVELS.index(so_far) - LEVELS.index(target)
        if abs(gap) >= 1:
            adjusted = step(target, 1 if gap > 0 else -1)
            decision.update({"target_level": adjusted, "adjusted_from": target,
                             "reason": plan["reason"] + f"; adjusted one step to {adjusted} because this "
                                                         f"session's earlier answers showed {so_far}"})
    return decision
