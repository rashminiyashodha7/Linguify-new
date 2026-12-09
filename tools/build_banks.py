"""Builds data/banks.json from the text extracts of the three research-derived question banks.
usage: python tools/build_banks.py   (run from C:\\Linguify-beta)"""
import json, os, re

SRC = os.path.join("data", "bank_source")
LEVEL = re.compile(r"\((A1|A2|B1|B2|C1|C2)\)")


def lines(name):
    text = open(os.path.join(SRC, name), encoding="utf-8", errors="replace").read()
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


CUE = re.compile(r"^(\d+)\s?\.\s?(?:\d+\s?\.\s?)?((Describe|Talk about).*)$", re.I)  # "201. 217. Describe ..."
SAY = re.compile(r"\s*(You should (say|mention)|Please tell me):?\s*$", re.I)


def part2():
    cards, cur = [], None
    for l in lines("part2.txt"):
        if not l:
            continue
        m = CUE.match(l)
        if m:
            cur = {"cue": SAY.sub("", m.group(2)).strip(), "bullets": [], "closing": "", "open": True}
            cards.append(cur)
            continue
        if cur is None:
            continue
        if re.match(r"^[^\w\"'(]+\s*\w", l) or l.startswith("o "):
            text = re.sub(r"^([^\w\"'(]+|o )\s*", "", l).strip()
            cur["open"] = False
            if re.match(r"^(and )?explain", text, re.I):  # "· And explain ..." is the closing, not a bullet
                cur["closing"] = text[0].lower() + text[1:]
            else:
                cur["bullets"].append(text)
        elif re.match(r"^(and )?explain", l, re.I):
            cur["open"] = False
            cur["closing"] = l[0].lower() + l[1:]
        elif re.match(r"^(you should say|you should mention|please tell me|say:)", l, re.I):
            cur["open"] = False
        elif cur["open"]:  # the cue itself wrapped onto the next line
            cur["cue"] = SAY.sub("", cur["cue"] + " " + l).strip()
        elif cur["closing"]:
            cur["closing"] += " " + l
        elif cur["bullets"]:  # a bullet point wrapped onto the next line
            cur["bullets"][-1] += " " + l
    out = []
    for c in cards:
        c.pop("open")
        c["bullets"] = [b for b in c["bullets"] if not re.match(r"^(you should (say|mention)|please tell me)\W*$", b, re.I)]
        if c["bullets"] and not c["closing"]:  # "... visit And say how ..." glued onto the last bullet
            parts = re.split(r"\s+(?=[Aa]nd (?:explain|say)\b)", c["bullets"][-1], maxsplit=1)
            if len(parts) == 2:
                c["bullets"][-1], c["closing"] = parts[0].strip(), parts[1][0].lower() + parts[1][1:]
        c["cue"] = re.sub(r"\s*(You)?\s*$", "", c["cue"]).strip()
        if 2 <= len(c["bullets"]) <= 5:
            out.append(c)
    return out


PROMPT_END = re.compile(r"(\?|\(why/why not\)|explain( more)?|reasons?|describe( more| your answer)?|"
                        r"your (view|viewpoint|opinion)|give reasons|discuss)\W*$", re.I)
IMPERATIVE = re.compile(r"^(describe|tell me|evaluate|discuss|compare|explain|assess|analy[sz]e|consider|"
                        r"what|why|how|in what|to what|should|do|does|is|are|can|would|will|has|have)\b", re.I)


def part3():
    qs, cur, started = [], None, False
    for l in lines("part3.txt"):
        if not l:
            continue
        if not started:  # skip the instructions block (its numbered OREA steps are not questions)
            started = l.lower().startswith("questions")
            continue
        m = re.match(r"^(\d+)\s?\.\s?(.+)$", l)
        if m:
            head, sep, tail = m.group(2).partition(":")
            if sep and len(head.split()) <= 5 and tail.strip():
                cur = {"theme": head.strip(), "q": tail.strip()}
            else:
                cur = {"theme": None, "q": m.group(2).strip()}
            qs.append(cur)
        elif cur is not None and not cur["q"].endswith("?"):
            cur["q"] += " " + l
    return [q for q in qs if "?" in q["q"] or PROMPT_END.search(q["q"]) or IMPERATIVE.match(q["q"])]


banks = {"part_1": part1(), "part_2": part2(), "part_3": part3()}
json.dump(banks, open(os.path.join("data", "banks.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print({k: len(v) for k, v in banks.items()},
      "part_1 questions:", sum(len(t["questions"]) for t in banks["part_1"]))
