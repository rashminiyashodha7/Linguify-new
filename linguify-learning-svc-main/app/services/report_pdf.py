"""PDF versions of the session report and of the full progress report (reportlab).

The reports are in English: they are about an English speaking assessment and are made to be shown to others
(teachers, recruiters). Errors in the answer are shown struck through in red, each followed by its correction in
green, as on the screen.
"""
import io
import math
import os
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib import colors
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from app.services.reports import PDF_MAX_SESSIONS, REPORT_WINDOW_DAYS

BRAND = colors.HexColor("#4f46e5")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748b")
LINE = colors.HexColor("#e2e8f0")
SOFT = colors.HexColor("#f8fafc")
RED = "#b91c1c"
GREEN = "#047857"
CRIT_COLORS = {"fluency_coherence": colors.HexColor("#4f46e5"), "lexical_resource": colors.HexColor("#8b5cf6"),
               "grammar": colors.HexColor("#10b981")}

TRACK = {"general": "General speaking", "workplace": "Workplace and interview speaking"}
PART = {"general": {"part_1": "Part 1 - Interview", "part_2": "Part 2 - Long turn", "part_3": "Part 3 - Discussion"},
        "workplace": {"part_1": "Part 1 - Interview questions", "part_2": "Part 2 - Describe an experience",
                      "part_3": "Part 3 - Workplace discussion"}}
CRIT = {"fluency_coherence": "Fluency and coherence", "lexical_resource": "Vocabulary", "grammar": "Grammar"}
DIM = {"confidence": "Confidence", "relevance": "Relevance", "accuracy": "Accuracy", "meaning": "Meaning",
       "situational_usage": "Right for the situation"}
STATUS = {"good": "Good", "developing": "Developing", "focus": "Focus here", "not_measured": "Not measured"}
STATUS_COLOR = {"good": GREEN, "developing": "#b45309", "focus": RED, "not_measured": "#64748b"}
TYPE = {"grammar": "Grammar", "word_choice": "Word choice", "collocation": "Word partnership",
        "vocabulary": "Vocabulary", "appropriacy": "Appropriacy", "register": "Formal / informal",
        "coherence": "Linking ideas"}
COMP = {"interview": "Being interviewed", "experience": "Describing experience", "putting_a_case": "Putting a case",
        "meetings": "Taking part in meetings", "cooperation": "Working together on a task",
        "information_exchange": "Exchanging information"}
STATEMENT = ("Speaking level assessed by Linguify from timed, recorded speaking assessments, scored on fluency and "
             "coherence, vocabulary and grammar against the published CEFR and IELTS Speaking descriptors "
             "(pronunciation is assessed separately). Results can be reviewed by a qualified teacher.")


def _register_fonts():
    """A TrueType font with curly quotes and dashes when one is available; Helvetica otherwise."""
    win = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts")
    for reg, bold, ital in ((os.path.join(win, "arial.ttf"), os.path.join(win, "arialbd.ttf"),
                             os.path.join(win, "ariali.ttf")),
                            ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf")):
        if all(os.path.exists(p) for p in (reg, bold, ital)):
            try:
                pdfmetrics.registerFont(TTFont("Body", reg))
                pdfmetrics.registerFont(TTFont("Body-Bold", bold))
                pdfmetrics.registerFont(TTFont("Body-Italic", ital))
                addMapping("Body", 0, 0, "Body")
                addMapping("Body", 1, 0, "Body-Bold")
                addMapping("Body", 0, 1, "Body-Italic")
                addMapping("Body", 1, 1, "Body-Bold")
                return "Body", "Body-Bold"
            except Exception:  # a damaged font file: fall back
                continue
    return "Helvetica", "Helvetica-Bold"


FONT, BOLD = _register_fonts()


def _styles():
    base = dict(fontName=FONT, textColor=SLATE, fontSize=9.5, leading=13.5)
    return {
        "title": ParagraphStyle("title", **{**base, "fontName": BOLD, "fontSize": 18, "leading": 22,
                                            "textColor": colors.HexColor("#0f172a")}),
        "h2": ParagraphStyle("h2", **{**base, "fontName": BOLD, "fontSize": 13, "leading": 17, "spaceBefore": 6,
                                      "spaceAfter": 4, "textColor": colors.HexColor("#0f172a")}),
        "h3": ParagraphStyle("h3", **{**base, "fontName": BOLD, "fontSize": 11, "leading": 15, "spaceBefore": 8,
                                      "spaceAfter": 3, "textColor": BRAND}),
        "label": ParagraphStyle("label", **{**base, "fontName": BOLD, "fontSize": 8.5, "textColor": MUTED,
                                            "spaceBefore": 5}),
        "body": ParagraphStyle("body", **base),
        "answer": ParagraphStyle("answer", **{**base, "fontSize": 10, "leading": 16}),
        "small": ParagraphStyle("small", **{**base, "fontSize": 8, "leading": 10.5, "textColor": MUTED}),
        "cell": ParagraphStyle("cell", **{**base, "fontSize": 8.5, "leading": 11}),
    }


def _t(text):
    """Plain text for a Paragraph: escaped, line breaks kept."""
    return escape(str(text or "")).replace("\n", "<br/>")


def _is_ielts(pathway):
    return str(pathway or "").upper() == "IELTS"


def _score(score, pathway):
    if score is None:
        return "-"
    return f"Band {float(score):.1f}" if _is_ielts(pathway) else f"{float(score):g} / 100"


def _criteria_line(crit):
    if not isinstance(crit, dict) or not crit:
        return ""
    return " · ".join(f"{CRIT.get(k, k)} {crit[k]:g}" if isinstance(crit[k], (int, float)) else f"{CRIT.get(k, k)} {crit[k]}"
                      for k in CRIT if k in crit)


def _marked(coaching, transcript):
    """The answer with each verified error struck through in red and its correction in green."""
    segs = (coaching or {}).get("segments") or []
    if not segs:
        return _t(transcript)
    corrections = (coaching or {}).get("corrections") or []
    out = []
    for s in segs:
        text = _t(s.get("text"))
        if s.get("kind") == "error":
            i = s.get("correction")
            c = corrections[i] if isinstance(i, int) and 0 <= i < len(corrections) else {}
            colour = "#64748b" if c.get("asr_uncertain") else RED
            out.append(f'<font color="{colour}"><strike>{text}</strike></font>'
                       f'<super><font size="6" color="#94a3b8">{(i or 0) + 1}</font></super> '
                       f'<font color="{GREEN}"><b>{_t(c.get("corrected"))}</b></font>')
        elif s.get("kind") == "unclear":
            out.append(f'<u>{text}</u>')
        else:
            out.append(text)
    return "".join(out)


def _evidence(d):
    e = d.get("evidence") or {}
    name = d.get("name")
    if name == "confidence":
        return (f"{e.get('speech_rate_wpm', '-')} words a minute, {e.get('pauses_per_minute', '-')} pauses and "
                f"{e.get('fillers_per_minute', '-')} fillers a minute")
    if name == "relevance":
        if not e.get("on_topic"):
            return "The answer did not stay on the question."
        n = e.get("questions_not_addressed")
        return f"{n} question(s) not answered" if n else "The answer stayed on the question."
    if name == "accuracy":
        return f"{e.get('errors', 0)} errors ({e.get('errors_per_100_words', '-')} per 100 words)"
    if name == "meaning":
        return f"{e.get('errors_that_change_meaning', 0)} error(s) that change the meaning"
    if name == "situational_usage":
        return f"{e.get('register_or_appropriacy_errors', 0)} formality or appropriacy error(s)"
    return ""


def _box(flowables, background=SOFT, border=LINE, width=None):
    t = Table([[flowables]], colWidths=[width or 174 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), background), ("BOX", (0, 0), (-1, -1), 0.6, border),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    return t


def _grid(rows, widths, st, header=True):
    data = [[Paragraph(c if isinstance(c, str) else str(c), st["cell"]) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2ff")))
    t.setStyle(TableStyle(style))
    return t


# --- charts -----------------------------------------------------------------------------------------------------

def _chart(series, pathway, title):
    """A line chart over the session number: series = [(label, colour, [(n, value), ...]), ...]."""
    series = [s for s in series if s[2]]
    if not series:
        return None
    width, height = 174 * mm, 62 * mm
    d = Drawing(width, height)
    d.add(String(0, height - 10, title, fontName=BOLD, fontSize=9.5, fillColor=SLATE))
    lp = LinePlot()
    lp.x, lp.y, lp.width, lp.height = 28, 22, width - 40, height - 48
    lp.data = [pts for _, _, pts in series]
    n = max(x for _, _, pts in series for x, _ in pts)
    lp.xValueAxis.valueMin, lp.xValueAxis.valueMax = 1, max(n, 2)
    lp.xValueAxis.valueStep = max(1, math.ceil(n / 12))
    top = 9 if _is_ielts(pathway) else 100
    lp.yValueAxis.valueMin, lp.yValueAxis.valueMax = 0, top
    lp.yValueAxis.valueStep = 1 if top == 9 else 20
    for axis in (lp.xValueAxis, lp.yValueAxis):
        axis.labels.fontName, axis.labels.fontSize = FONT, 7
        axis.strokeColor = colors.HexColor("#94a3b8")
    lp.yValueAxis.visibleGrid, lp.yValueAxis.gridStrokeColor = True, colors.HexColor("#f1f5f9")
    lp.xValueAxis.labelTextFormat = "%d"
    for i, (_, colour, _) in enumerate(series):
        lp.lines[i].strokeColor = colour
        lp.lines[i].strokeWidth = 1.6
        lp.lines[i].symbol = makeMarker("FilledCircle", size=3.2, fillColor=colour, strokeColor=colour)
    d.add(lp)
    d.add(String(lp.x + lp.width / 2, 4, "Session number (oldest to newest)", fontName=FONT, fontSize=7,
                 fillColor=MUTED, textAnchor="middle"))
    if len(series) > 1:
        lg = Legend()
        lg.x, lg.y = 150, height - 4
        lg.fontName, lg.fontSize = FONT, 7.5
        lg.alignment = "right"
        lg.columnMaximum, lg.dx, lg.dy, lg.deltax = 1, 7, 7, 115
        lg.colorNamePairs = [(c, label) for label, c, _ in series]
        d.add(lg)
    return d


# --- one session ------------------------------------------------------------------------------------------------

def session_flowables(rep, st):
    track = rep.get("track") or "general"
    pathway = rep.get("pathway")
    out = [Paragraph(f"Session of {_t(rep['date'])} · Day {rep.get('day', 1)} · {TRACK.get(track, track)}", st["h2"])]
    rows = [["Overall score", _score(rep.get("score"), pathway)], ["CEFR level", rep.get("level") or "-"],
            ["Parts answered", f"{rep.get('parts_completed', 0)} of 3"],
            ["Criteria (mean of the parts)", _criteria_line(rep.get("criteria")) or "-"]]
    if rep.get("target_level"):
        rows.append(["Questions aimed at", f"CEFR {rep['target_level']}"])
    out.append(_grid(rows, [50 * mm, 124 * mm], st, header=False))
    if not rep.get("detail_available"):
        out.append(Spacer(1, 4))
        out.append(Paragraph(f"The answers of sessions older than {REPORT_WINDOW_DAYS // 365} years are not included in "
                             "reports; the scores remain in the history.", st["small"]))
    for p in rep.get("parts", []):
        out.extend(_part_flowables(p, track, pathway, st, rep.get("detail_available")))
    return out


def _part_flowables(p, track, pathway, st, detailed):
    head = f"{PART.get(track, PART['general']).get(p.get('part'), p.get('part') or 'Answer')} · " \
           f"{_score(p.get('score'), pathway)} (CEFR {p.get('level') or '-'})"
    block = [Paragraph(_t(head), st["h3"])]
    line = _criteria_line(p.get("criteria"))
    if line:
        block.append(Paragraph(line, st["small"]))
    if p.get("reviewed"):
        block.append(Paragraph(f"Reviewed by a teacher (AI score {p.get('ai_score')}). {_t(p.get('review_note'))}",
                               st["small"]))
    if not detailed:
        return [KeepTogether(block)]
    comps = p.get("competencies") or []
    if comps:
        block.append(Paragraph("Evidence for: " + ", ".join(COMP.get(c, c) for c in comps), st["small"]))
    if p.get("question"):
        block += [Paragraph("Question", st["label"]), Paragraph(_t(p["question"]), st["body"])]
    out = [KeepTogether(block)]
    coaching = p.get("coaching") or {}
    if p.get("transcript") or coaching.get("segments"):
        out.append(Paragraph("Your answer (errors in red, corrections in green)", st["label"]))
        out.append(_box([Paragraph(_marked(coaching, p.get("transcript")), st["answer"])],
                        background=colors.white))
    corrections = coaching.get("corrections") or []
    if corrections:
        out.append(Paragraph(f"Corrections ({len(corrections)})", st["label"]))
        rows = [["#", "You said", "Better", "Type and reason"]]
        for i, c in enumerate(corrections, 1):
            why = TYPE.get(c.get("type"), c.get("type") or "")
            if c.get("meaning_impact"):
                why += " · changes the meaning"
            if c.get("explanation"):
                why += f". {_t(c['explanation'])}"
            if c.get("asr_uncertain"):
                why += " (the recogniser may have misheard this)"
            rows.append([str(i), f'<font color="{RED}"><strike>{_t(c.get("original"))}</strike></font>',
                         f'<font color="{GREEN}"><b>{_t(c.get("corrected"))}</b></font>', why])
        out.append(_grid(rows, [8 * mm, 42 * mm, 42 * mm, 82 * mm], st))
    elif coaching:
        out.append(Paragraph("No errors were found in this answer.", st["small"]))
    if coaching.get("unanswered"):
        out.append(Paragraph("Questions not answered", st["label"]))
        out.append(Paragraph("<br/>".join("• " + _t(u) for u in coaching["unanswered"]), st["body"]))
    if coaching.get("model_answer"):
        lvl = f" (CEFR {coaching['model_answer_level']})" if coaching.get("model_answer_level") else ""
        out.append(Paragraph(f"Model answer{lvl}", st["label"]))
        out.append(_box([Paragraph(_t(coaching["model_answer"]), st["body"])],
                        background=colors.HexColor("#eef2ff"), border=colors.HexColor("#c7d2fe")))
    vocab = coaching.get("vocabulary") or []
    if vocab:
        out.append(Paragraph("Vocabulary to use", st["label"]))
        rows = [["Word or phrase", "Meaning and example", "When to use it"]]
        for v in vocab:
            rows.append([f"<b>{_t(v.get('item'))}</b>" + (" (you used it)" if v.get("used_by_learner") else ""),
                         f"{_t(v.get('meaning'))}<br/><i>\u201c{_t(v.get('example'))}\u201d</i>", _t(v.get("situation"))])
        out.append(_grid(rows, [40 * mm, 84 * mm, 50 * mm], st))
    delivery = coaching.get("delivery") or []
    if delivery:
        out.append(Paragraph("Delivery profile", st["label"]))
        rows = [["Dimension", "Status", "Evidence"]]
        for d in delivery:
            colour = STATUS_COLOR.get(d.get("status"), "#64748b")
            rows.append([DIM.get(d.get("name"), d.get("name") or ""),
                         f'<font color="{colour}"><b>{STATUS.get(d.get("status"), d.get("status") or "")}</b></font>',
                         _t(_evidence(d))])
        out.append(_grid(rows, [40 * mm, 28 * mm, 106 * mm], st))
    notes = [("Feedback", p.get("feedback")), ("Focus on", p.get("weakness")), ("Next step", p.get("next_step"))]
    rows = [[k, _t(v)] for k, v in notes if v]
    m = p.get("metrics") if isinstance(p.get("metrics"), dict) else {}
    if m:
        measured = [f"{m.get('word_count', '-')} words", f"{m.get('speech_rate_wpm', '-')} words a minute",
                    f"{m.get('silent_pauses', '-')} pauses", f"{m.get('filled_pauses', '-')} fillers"]
        if m.get("mtld"):
            measured.append(f"MTLD {m['mtld']}")
        rows.append(["Measured", ", ".join(str(x) for x in measured)])
    intel = ((p.get("audit") or {}).get("intelligibility") or {}) if isinstance(p.get("audit"), dict) else {}
    if intel.get("label"):
        rows.append(["Clarity of speech", _t(intel["label"])])
    if rows:
        out.append(Spacer(1, 5))
        out.append(_grid(rows, [30 * mm, 144 * mm], st, header=False))
    out.append(Spacer(1, 6))
    return out


# --- documents --------------------------------------------------------------------------------------------------

def _doc(buf, title, verify=None):
    """The page template: footer with the verification code on every page, and the recipient's name across
    each page as a watermark (a copy passed on shows whom it was made for)."""
    verify = verify or {}
    mark = f"Prepared for {verify['recipient']}" if verify.get("recipient") else None

    def footer(canvas, doc):
        canvas.saveState()
        if mark:
            canvas.setFont(BOLD, 30)
            canvas.setFillColor(colors.Color(0.31, 0.27, 0.9, alpha=0.06))
            canvas.translate(A4[0] / 2, A4[1] / 2)
            canvas.rotate(35)
            canvas.drawCentredString(0, 0, mark[:60])
            canvas.rotate(-35)
            canvas.translate(-A4[0] / 2, -A4[1] / 2)
        canvas.setFont(FONT, 7)
        canvas.setFillColor(MUTED)
        left = f"Linguify · {title} · generated {datetime.utcnow():%Y-%m-%d}"
        if verify.get("code"):
            left += f" · verify: {verify['code']} at {verify.get('url', '')}"
        canvas.drawString(18 * mm, 10 * mm, left)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=18 * mm, title=title, author="Linguify")
    return doc, footer


def _qr(url, size=26 * mm):
    from reportlab.graphics.barcode.qr import QrCodeWidget
    w = QrCodeWidget(url)
    x0, y0, x1, y1 = w.getBounds()
    d = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0])
    d.add(w)
    return d


def _heading(title, name, st, verify):
    """Title and name, with the QR code and verification code on the right when the document is signed."""
    left = [Paragraph(_t(title), st["title"]), Paragraph(_t(name), st["body"])]
    if verify and verify.get("recipient"):
        left.append(Paragraph(f"Prepared for: {_t(verify['recipient'])}", st["small"]))
    if not verify or not verify.get("code"):
        return left + [Spacer(1, 8)]
    right = [_qr(verify.get("url") or verify["code"]),
             Paragraph(f"<b>{_t(verify['code'])}</b><br/>Scan or open<br/>{_t(verify.get('url', ''))}", st["small"])]
    t = Table([[left, right]], colWidths=[134 * mm, 40 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (1, 0), "CENTER"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return [t, Paragraph("Check this document's content and status with its code: an edited copy shows "
                         "different values from the verified record.", st["small"]), Spacer(1, 8)]


def session_pdf(rep, name, verify=None):
    st = _styles()
    buf = io.BytesIO()
    doc, footer = _doc(buf, "Session report", verify)
    story = _heading("Speaking session report", name, st, verify)
    story += session_flowables(rep, st)
    story += [Spacer(1, 10), Paragraph(STATEMENT, st["small"])]
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


def full_pdf(name, block, details, other=None, include_details=True, verify=None):
    """block: the track's history (reports.track_block); details: its session reports, newest first."""
    st = _styles()
    buf = io.BytesIO()
    doc, footer = _doc(buf, "Speaking progress report", verify)
    pathway = block["pathway"]
    track = block["track"]
    hist = block["history"]
    story = _heading("Speaking progress report", f"{name} · {TRACK.get(track, track)} · {pathway} scale", st, verify)
    gain = block.get("improvement_index")
    rows = [["Current level (mean of the last three sessions)",
             f"CEFR {block['current_level']} · {_score(block['current_level_score'], pathway)}"],
            ["Latest session", f"{_score(block['latest_overall_score'], pathway)} on {hist[-1]['date']}"],
            ["Sessions", f"{block['sessions']} from {block['first_date']} to {block['last_date']}"],
            ["Criteria (recent)", _criteria_line(block.get("criteria")) or "-"],
            ["Improvement index", (f"{gain['value'] * 100:+.0f}% ({gain['first']} to {gain['latest']}): the share of the "
                                   "possible improvement achieved") if gain else "Needs three sessions"]]
    if other:
        rows.append([f"{TRACK.get(other['track'], other['track'])}",
                     f"CEFR {other['current_level']} · {_score(other['current_level_score'], other['pathway'])} over "
                     f"{other['sessions']} session(s) (reported separately)"])
    story.append(_grid(rows, [58 * mm, 116 * mm], st, header=False))
    story.append(Spacer(1, 10))
    chart = _chart([("Overall", BRAND, [(r["n"], float(r["score"])) for r in hist])], pathway,
                   "Score history (every session)")
    if chart:
        story += [chart, Spacer(1, 6)]
    chart = _chart([(CRIT[k], CRIT_COLORS[k], [(r["n"], float(r["criteria"][k])) for r in hist
                                               if isinstance((r.get("criteria") or {}).get(k), (int, float))])
                    for k in CRIT], pathway, "Criterion progress")
    if chart:
        story += [chart, Spacer(1, 6)]
    story.append(Paragraph("Every session", st["h2"]))
    table = [["#", "Date", "Day", "Score", "Level", "Parts", "Notes"]]
    for r in reversed(hist):
        note = ", ".join(x for x in ("teacher reviewed" if r.get("reviewed") else "",
                                     "awaiting review" if r.get("pending_review") else "",
                                     "recruiter screening" if r.get("screening") else "") if x)
        table.append([str(r["n"]), r["date"], str(r["day"]), _score(r["score"], pathway), r["level"],
                      f"{r['parts_completed']}/3", note])
    story.append(_grid(table, [10 * mm, 24 * mm, 12 * mm, 28 * mm, 14 * mm, 14 * mm, 72 * mm], st))
    story.append(Spacer(1, 6))
    if include_details and details:
        story.append(Paragraph(
            f"The detailed answers of the {len(details)} most recent session(s) of the last {REPORT_WINDOW_DAYS // 365} "
            f"years follow (at most {PDF_MAX_SESSIONS}). Each session's own report can be downloaded separately.",
            st["small"]))
        for rep in details:
            story.append(PageBreak())
            story += session_flowables(rep, st)
    elif not include_details:
        story.append(Paragraph("The learner has not shared their answers; this report shows the scores only.",
                               st["small"]))
    story += [Spacer(1, 10), Paragraph(STATEMENT, st["small"])]
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
