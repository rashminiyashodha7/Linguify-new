"""Builds data/banks.json from the text extracts of the three research-derived question banks.
usage: python tools/build_banks.py   (run from C:\\Linguify-beta)"""
import json, os, re

SRC = os.path.join("data", "bank_source")
LEVEL = re.compile(r"\((A1|A2|B1|B2|C1|C2)\)")


def lines(name):
    text = open(os.path.join(SRC, name), encoding="utf-8", errors="ignore").read()
    return [re.sub(r"\s+", " ", l).strip() for l in text.split("\n")]


def part1():
    topics, cur, item = [], None, None
    for l in lines("part1.txt"):
        if not l:
            continue
        m = re.match(r"^(\d+)\s?\.\s?(.*)$", l)
        if m and not m.group(2).rstrip().endswith(("?", ")")) and "?" not in m.group(2):
            cur = {"topic": m.group(2).strip(), "questions": []}
            topics.append(cur)
        elif m and cur is not None:
            cur["questions"].append(m.group(2))
        elif cur is not None and cur["questions"] and not l.startswith(("•", "�")):
            cur["questions"][-1] += " " + l  # wrapped line, e.g. a level tag on the next line
    out = []
    for t in topics:
        qs = []
        for q in t["questions"]:
            lv = LEVEL.search(q)
            qs.append({"q": LEVEL.sub("", q).strip(), "level": lv.group(1) if lv else None})
        if len(qs) >= 4:
            out.append({"topic": t["topic"], "questions": qs})
    return out


def part2():
    cards, cur = [], None
    for l in lines("part2.txt"):
        if not l:
            continue
        m = re.match(r"^(\d+)\s?\.\s?((Describe|Talk about).*)$", l, re.I)
        if m:
            cur = {"cue": re.sub(r"\s*(You should (say|mention)|Please tell me):?\s*$", "", m.group(2)).strip(),
                   "bullets": [], "closing": ""}
            cards.append(cur)
        elif cur is None:
            continue
        elif re.match(r"^[^\w\"'(]+\s*\w", l) or l.startswith("o "):
            cur["bullets"].append(re.sub(r"^([^\w\"'(]+|o )\s*", "", l).strip())
        elif re.match(r"^(and )?explain", l, re.I):
            cur["closing"] = l[0].lower() + l[1:]
        elif l.lower().startswith(("you should say", "you should mention", "please tell me")):
            continue
        elif cur["closing"]:
            cur["closing"] += " " + l
    return [c for c in cards if 2 <= len(c["bullets"]) <= 5]


def part3():
    qs, cur = [], None
    for l in lines("part3.txt"):
        if not l:
            continue
        m = re.match(r"^(\d+)\s?\.\s?(.+)$", l)
        if m:
            head, sep, tail = m.group(2).partition(":")
            if sep and len(head.split()) <= 5:
                cur = {"theme": head.strip(), "q": tail.strip()}
            else:
                cur = {"theme": None, "q": m.group(2).strip()}
            qs.append(cur)
        elif cur is not None and not cur["q"].endswith("?"):
            cur["q"] += " " + l
    return [q for q in qs if q["q"].endswith("?")]


banks = {"part_1": part1(), "part_2": part2(), "part_3": part3()}
json.dump(banks, open(os.path.join("data", "banks.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print({k: len(v) for k, v in banks.items()},
      "part_1 questions:", sum(len(t["questions"]) for t in banks["part_1"]))
