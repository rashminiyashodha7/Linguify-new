"""Scenario tests of the level policy (placement, progression, regression, recovery).

Each scenario is a learner's sequence of session scores with the decision the policy must take. The policy is
deterministic, so these tests prove its behaviour exactly; tools/research/progression_simulation.py then
measures how it behaves when scores contain the measured scoring noise.

usage (from "Linguify new"; no services, database or API key needed):
  python tools\\research\\test_level_policy.py          prints a table of every scenario and fails on any error
"""
import importlib.util
import os
import sys

# the module is loaded on its own (it has no dependencies), so no service packages need to be installed
_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-learning-svc-main", "app",
                     "services", "level_policy.py")
_spec = importlib.util.spec_from_file_location("level_policy", _PATH)
lp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lp)

CRIT = ("fluency_coherence", "lexical_resource", "grammar")


def sessions(scores, crit=None, metrics=None):
    out = []
    for i, s in enumerate(scores):
        c = (crit[i] if crit else {k: s for k in CRIT})
        out.append({"session_id": f"s{i + 1}", "date": f"2026-11-{i + 1:02d}", "raw": s, "criteria": c,
                    "metrics": (metrics[i] if metrics else {})})
    return out


RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))


# 1. First assessment: mixed-level placement
st = lp.learner_state([], "IELTS")
d1 = lp.target_for(None, "part_1", {}, "IELTS")
d2 = lp.target_for(None, "part_2", {"part_1": 6.0}, "IELTS")
d3 = lp.target_for(None, "part_3", {"part_1": 6.0, "part_2": 4.5}, "IELTS")
check("placement: no history gives the placement plan", st["status"] == "placement" and st["next"]["mode"] == "placement")
check("placement: Part 1 is the A2-C1 staircase", d1.get("staircase") == ["A2", "B1", "B2", "C1"], d1["reason"])
check("placement: Part 2 follows the Part 1 answer (6.0 -> B2)", d2["target_level"] == "B2", d2["reason"])
check("placement: Part 3 follows Parts 1-2 (mean 5.25 -> B1)", d3["target_level"] == "B1", d3["reason"])
d2c = lp.target_for(None, "part_2", {"part_1": 72}, "CEFR")
check("placement (CEFR): Part 1 at 72 -> Part 2 at C1", d2c["target_level"] == "C1", d2c["reason"])

# 2. Placed at B1 in the upper half: Part 3 stretches one step
st = lp.learner_state(sessions([5.0]), "IELTS")
check("placed B1 (5.0): working level B1", st["working_level"] == "B1" and st["placement"]["level"] == "B1")
check("placed B1 upper half: stretch, Part 3 at B2", st["next"]["mode"] == "stretch" and st["next"]["targets"]["part_3"] == "B2",
      st["next"]["reason"])

# 3. Rising: two sessions averaging at the next level step up one level, never two
st = lp.learner_state(sessions([5.5, 6.0]), "IELTS")
check("step up: two sessions averaging at B2 (5.5, 6.0) -> B2", st["working_level"] == "B2",
      st["history"][-1]["decision"])
st = lp.learner_state(sessions([5.0, 5.0]), "IELTS")
check("upper half of B1 twice (5.0, 5.0) is not yet B2: stays B1, stretch", st["working_level"] == "B1" and
      st["next"]["mode"] == "stretch")
st = lp.learner_state(sessions([4.0, 7.5]), "IELTS")
check("clear rise (B1 then C1): one step at a time (B1 -> B2)", st["working_level"] == "B2", st["history"][-1]["decision"])
check("clear rise: trend is rising", st["trend"] == "rising")
st = lp.learner_state(sessions([4.5, 5.0]), "IELTS")
check("small rise inside B1 (4.5 -> 5.0): no step yet", st["working_level"] == "B1")

# 4. Plateau in the lower half: consolidate
st = lp.learner_state(sessions([4.5, 4.5, 4.5]), "IELTS")
check("plateau (4.5 x3): stays at B1, consolidate", st["working_level"] == "B1" and st["next"]["mode"] == "consolidate")
check("plateau: trend stable", st["trend"] == "stable")

# 5. Scoring noise at a level boundary does not move the learner
st = lp.learner_state(sessions([6.0, 5.5, 6.0, 5.5]), "IELTS")
check("noise at the B2 boundary: no level change", st["working_level"] == "B2" and
      not [e for e in st["events"] if e["event"] in ("level_down", "level_up")])

# 6. Regression: an advanced learner drops; the system detects it, compares with earlier sessions and steps down
crit = [{"fluency_coherence": 7.5, "lexical_resource": 7.5, "grammar": 7.5}] * 3 + \
       [{"fluency_coherence": 5.0, "lexical_resource": 7.5, "grammar": 7.25}]
metrics = [{"pauses_per_minute": 6.0, "speech_rate_wpm": 130}] * 3 + [{"pauses_per_minute": 12.0, "speech_rate_wpm": 95}]
st = lp.learner_state(sessions([7.5, 7.5, 7.5, 6.58], crit, metrics), "IELTS")
names = [d["name"] for d in st["comparison"]["declined"]]
check("drop (C1 7.5 -> 6.6, -0.9 band): detected", st["drop"]["detected"] and st["trend"] == "dropping")
check("drop: one step down (C1 -> B2)", st["working_level"] == "B2", st["history"][-1]["decision"])
check("drop: fluency (-2.5) named as the declined criterion; grammar (-0.25, within noise) and lexis not",
      "fluency_coherence" in names and "lexical_resource" not in names and "grammar" not in names, str(names))
check("drop: pauses and speech rate named as declined measures", "pauses_per_minute" in names and "speech_rate_wpm" in names)
check("drop: next assessment is in recover mode at B2", st["next"]["mode"] == "recover" and
      set(st["next"]["targets"].values()) == {"B2"}, st["next"]["reason"])
check("drop: focus is the declined criterion", st["focus"]["criteria"] == ["fluency_coherence"])

# 6b. A dip beyond noise that stays inside the level: trend 'dropping', but no alert and no level change
st = lp.learner_state(sessions([6.75, 6.75, 6.75, 5.75]), "IELTS")
check("dip inside B2 (6.75 -> 5.75): trend dropping, no drop alert, stays B2", st["trend"] == "dropping" and
      not st["drop"]["detected"] and st["working_level"] == "B2")

# 7. A very large single drop still moves one step only, and is marked large (check the recording / a teacher)
st = lp.learner_state(sessions([7.5, 7.5, 3.5]), "IELTS")
check("large drop (C1 -> A2 score): one step down only", st["working_level"] == "B2" and st["drop"]["large"])

# 8. Recovery: after the drop the learner climbs back step by step and the system marks the recovery
st = lp.learner_state(sessions([7.5, 7.5, 5.5, 7.0, 7.5]), "IELTS")
ev = [e["event"] for e in st["events"]]
check("recovery: back to C1 when the last two sessions average at C1 again", st["working_level"] == "C1")
check("recovery: events placement, drop_detected, level_down, level_up, recovered",
      ev == ["placement", "drop_detected", "level_down", "level_up", "recovered"], str(ev))
st = lp.learner_state(sessions([7.5, 7.5, 5.5, 7.0]), "IELTS")
check("recovering but not yet back: recover mode towards C1", st["next"]["mode"] == "recover" and
      st["working_level"] == "B2" and st["peak_level"] == "C1")

# 9. Slow decline: no single change is beyond noise, but the two-session mean falls below the margin
st = lp.learner_state(sessions([58, 51, 48]), "CEFR")
check("slow decline (CEFR 58, 51, 48): B2 -> B1", st["working_level"] == "B1" and
      "drop_detected" not in [e["event"] for e in st["events"]], st["history"][-1]["decision"])
st = lp.learner_state(sessions([56, 53, 52]), "CEFR")
check("small dip near the cut (CEFR 56, 53, 52): stays B2 (within the hysteresis margin)",
      st["working_level"] == "B2")

# 10. In-session adjustment: a learner far below the target in Part 1 gets an easier Part 2
st = lp.learner_state(sessions([6.0, 6.5]), "IELTS")
d = lp.target_for(st, "part_2", {"part_1": 4.0}, "IELTS")
check("in-session: B2 learner answers Part 1 at B1 -> Part 2 at B1", d["target_level"] == "B1" and
      d.get("adjusted_from") == "B2", d["reason"])
d = lp.target_for(st, "part_2", {"part_1": 6.0}, "IELTS")
check("in-session: Part 1 at the working level -> no adjustment", d["target_level"] == st["next"]["targets"]["part_2"]
      and "adjusted_from" not in d)

# 11. C2 is the ceiling; A1 the floor
st = lp.learner_state(sessions([9.0, 9.0, 9.0]), "IELTS")
check("ceiling: C2 stays C2 and does not stretch past it", st["working_level"] == "C2" and st["next"]["targets"]["part_3"] == "C2")
st = lp.learner_state(sessions([1.0, 1.0]), "IELTS")
check("floor: A1 stays A1", st["working_level"] == "A1")

w = max(len(n) for n, _, _ in RESULTS)
for name, ok, detail in RESULTS:
    print(f"{'PASS' if ok else 'FAIL'}  {name:<{w}}  {detail}")
failed = [n for n, ok, _ in RESULTS if not ok]
print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} scenario checks passed (policy {lp.POLICY_VERSION})")
sys.exit(1 if failed else 0)
