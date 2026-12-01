"""Analysis — Model layer: renders a grid + content analysis as a 16:9 PowerPoint deck.

Pure rendering (no DB). Quote text is only ever copied from the resolved citations
(verbatim transcript turns); it is shrunk to fit, never paraphrased or cut.
"""

from __future__ import annotations

import io
import math
from datetime import datetime
from typing import Optional

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from .schemas import CitationOut, GridDetailOut, ReportOut

FONT = "Calibri"
INK = RGBColor(0x1E, 0x29, 0x3B)
MUTED = RGBColor(0x94, 0xA3, 0xB8)
SUBTLE = RGBColor(0x64, 0x74, 0x8B)
ACCENT = RGBColor(0x4F, 0x46, 0xE5)
LIGHT = RGBColor(0xF1, 0xF5, 0xF9)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LINE = RGBColor(0xE2, 0xE8, 0xF0)

W, H = 13.333, 7.5
MARGIN = 0.6
MAX_QUOTES_PER_SLIDE = 4
MAX_VOICE_SLIDES = 2
POINTS_PER_SLIDE = 6
ROWS_PER_SLIDE = 7
QUESTIONS_PER_SLIDE = 5
CELL_CHARS = 95


def clip(text: str, n: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def fit_font(text: str, w_in: float, h_in: float, max_pt: float, min_pt: float = 9) -> float:
    """Largest font size (pt) whose wrapped text is estimated to fit the box."""
    text = text or ""
    size = max_pt
    while size > min_pt:
        chars_per_line = max(1, int(w_in * 72 / (size * 0.52)))
        lines = sum(max(1, math.ceil(len(p) / chars_per_line)) for p in text.split("\n"))
        if lines * size * 1.25 / 72 <= h_in:
            return size
        size -= 0.5
    return min_pt


def stamp(c: CitationOut) -> str:
    if c.start_sec is None:
        return ""
    s = int(c.start_sec)
    return f" · {s // 60}:{s % 60:02d}"


def ai_label(mode: Optional[str], model: Optional[str]) -> str:
    if mode == "extractive":
        return "Extractive"
    m = f"{mode or ''} {model or ''}".lower()
    if "gemini" in m:
        return "Gemini"
    if "claude" in m:
        return "Claude"
    return (mode or "Extractive").capitalize()


class Deck:
    def __init__(self, footer: str):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(W), Inches(H)
        self.footer = footer

    # --- primitives -------------------------------------------------------------
    def slide(self):
        return self.prs.slides.add_slide(self.prs.slide_layouts[6])

    def text(self, s, x, y, w, h, text, size, *, bold=False, color=INK, italic=False,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, fit: Optional[float] = None):
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
            setattr(tf, side, Inches(0.05))
        if fit is not None:
            size = fit_font(text, w - 0.1, h - 0.1, fit, size)
        lines = text.split("\n")
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            r = p.add_run()
            r.text = line
            f = r.font
            f.name, f.size, f.bold, f.italic = FONT, Pt(size), bold, italic
            f.color.rgb = color
        return tb

    def rect(self, s, x, y, w, h, fill, shape=MSO_SHAPE.RECTANGLE):
        r = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
        r.fill.solid()
        r.fill.fore_color.rgb = fill
        r.line.fill.background()
        r.shadow.inherit = False
        return r

    def frame(self, s, title: str, kicker: str = ""):
        self.rect(s, 0, 0, 0.18, H, ACCENT)
        if kicker:
            self.text(s, MARGIN, 0.35, W - 2 * MARGIN, 0.3, kicker.upper(), 11, bold=True, color=ACCENT)
        self.text(s, MARGIN, 0.65, W - 2 * MARGIN, 1.0, clip(title, 240), 26, bold=True,
                  anchor=MSO_ANCHOR.TOP, fit=26)
        self.text(s, MARGIN, H - 0.45, W - 2 * MARGIN, 0.3, self.footer, 9, color=MUTED)

    def bytes(self) -> bytes:
        buf = io.BytesIO()
        self.prs.save(buf)
        return buf.getvalue()


def _chunks(items: list, n: int) -> list[list]:
    return [items[i:i + n] for i in range(0, len(items), n)] or [[]]


def pick_quotes(q) -> list[CitationOut]:
    """Strongest quotes: lead with each key point's first quote, then the rest; short ones first."""
    seen, ordered = set(), []
    firsts = [p.citations[0] for p in q.points if p.citations]
    rest = [c for p in q.points for c in p.citations[1:]]
    for c in firsts + rest:
        key = (c.transcript_id, c.segment_idx)
        if key not in seen and c.text.strip():
            seen.add(key)
            ordered.append(c)
    reasonable = [c for c in ordered if len(c.text) <= 600]
    pool = reasonable or ordered
    return pool[: MAX_QUOTES_PER_SLIDE * MAX_VOICE_SLIDES]


def build_deck(grid: GridDetailOut, rep: ReportOut, project_name: str, masked: bool = False) -> bytes:
    ai = ai_label(rep.mode, rep.model)
    deck = Deck(f"Generated by Qual Engine · AI: {ai}" + (" · Personal data masked (UU PDP)" if masked else ""))
    date = f"{(rep.generated_at or datetime.utcnow()):%d %B %Y}"
    n_part = rep.participants or len(grid.participants)
    n_int = rep.interviews or grid.interview_count

    # 1. title
    s = deck.slide()
    deck.rect(s, 0, 0, W, H, INK)
    deck.rect(s, MARGIN, 2.2, 0.9, 0.08, ACCENT)
    deck.text(s, MARGIN, 2.4, W - 2 * MARGIN, 1.6, clip(grid.name, 160), 40, bold=True, color=WHITE, fit=40)
    deck.text(s, MARGIN, 4.1, W - 2 * MARGIN, 0.5, clip(project_name, 160), 20, color=RGBColor(0xCB, 0xD5, 0xE1))
    deck.text(s, MARGIN, 4.7, W - 2 * MARGIN, 0.4,
              f"{n_int} interview{'s' if n_int != 1 else ''} · {n_part} participant{'s' if n_part != 1 else ''}",
              16, color=RGBColor(0xCB, 0xD5, 0xE1))
    deck.text(s, MARGIN, 5.15, W - 2 * MARGIN, 0.4, date, 14, color=MUTED)
    if masked:
        deck.text(s, MARGIN, 5.6, W - 2 * MARGIN, 0.4, "Personal data masked (UU PDP)", 14, bold=True, color=ACCENT)
    deck.text(s, MARGIN, H - 0.5, W - 2 * MARGIN, 0.3, deck.footer, 10, color=MUTED)

    # 2. agenda
    s = deck.slide()
    deck.frame(s, "Research questions", "Agenda")
    lines = "\n".join(f"Q{i}.  {clip(q.text, 170)}" for i, q in enumerate(rep.questions, start=1))
    deck.text(s, MARGIN, 1.9, W - 2 * MARGIN, 4.9, lines, 18, fit=18)

    # 3. per question
    for i, q in enumerate(rep.questions, start=1):
        kicker = f"Question {i} of {len(rep.questions)}"
        point_pages = _chunks(q.points, POINTS_PER_SLIDE)
        for pi, pts in enumerate(point_pages):
            s = deck.slide()
            deck.frame(s, q.text, kicker + (" · key points (cont.)" if pi else ""))
            first = pi == 0
            if first:
                cov = q.coverage
                pct = cov.discussed / cov.total if cov.total else 0
                deck.rect(s, MARGIN, 1.8, 4.0, 0.12, LINE, MSO_SHAPE.ROUNDED_RECTANGLE)
                if pct > 0:
                    deck.rect(s, MARGIN, 1.8, 4.0 * pct, 0.12, ACCENT, MSO_SHAPE.ROUNDED_RECTANGLE)
                deck.text(s, MARGIN + 4.2, 1.68, 5, 0.35,
                          f"{cov.discussed} of {cov.total} participants", 13, bold=True, color=SUBTLE)
            body_y = 2.2
            if not q.summary and not q.points:
                deck.text(s, MARGIN, body_y + 0.3, W - 2 * MARGIN, 0.6,
                          "Not discussed by any participant.", 20, italic=True, color=MUTED)
                continue
            if first and q.summary:
                deck.rect(s, MARGIN, body_y, 5.6, 4.5, LIGHT, MSO_SHAPE.ROUNDED_RECTANGLE)
                deck.text(s, MARGIN + 0.2, body_y + 0.15, 5.2, 0.3, "SYNTHESIS", 10, bold=True, color=ACCENT)
                deck.text(s, MARGIN + 0.2, body_y + 0.5, 5.2, 3.85, q.summary, 16, fit=16)
                px, pw = MARGIN + 5.9, W - 2 * MARGIN - 5.9
            else:
                px, pw = MARGIN, W - 2 * MARGIN
            if pts:
                deck.text(s, px, body_y + 0.0, pw, 0.3, "KEY POINTS", 10, bold=True, color=ACCENT)
                row_h = min(0.75, 4.0 / len(pts))
                for k, p in enumerate(pts):
                    y = body_y + 0.4 + k * row_h
                    n = len(p.citations)
                    deck.text(s, px, y, pw - 1.3, row_h, "•  " + clip(p.text, 260), 14, fit=14)
                    deck.text(s, px + pw - 1.25, y, 1.25, row_h,
                              f"{n} quote{'s' if n != 1 else ''}", 11, bold=True, color=SUBTLE, align=PP_ALIGN.RIGHT)

        # voices
        quotes = pick_quotes(q)
        for vi, group in enumerate(_chunks(quotes, MAX_QUOTES_PER_SLIDE) if quotes else []):
            s = deck.slide()
            deck.frame(s, q.text, f"Question {i} · voices" + (f" ({vi + 1})" if len(quotes) > MAX_QUOTES_PER_SLIDE else ""))
            cw, ch, gap = (W - 2 * MARGIN - 0.3) / 2, 2.35, 0.25
            for k, c in enumerate(group):
                x = MARGIN + (k % 2) * (cw + 0.3)
                y = 1.85 + (k // 2) * (ch + gap)
                deck.rect(s, x, y, cw, ch, LIGHT, MSO_SHAPE.ROUNDED_RECTANGLE)
                deck.rect(s, x, y + 0.15, 0.06, ch - 0.3, ACCENT)
                deck.text(s, x + 0.2, y + 0.1, cw - 0.4, ch - 0.75, f"“{c.text.strip()}”", 15, italic=True, fit=15)
                deck.text(s, x + 0.2, y + ch - 0.62, cw - 0.4, 0.55,
                          f"{c.speaker_label}\n{clip(c.transcript_title, 60)}{stamp(c)}", 10, color=SUBTLE)

    # 4. participant x question table
    cells = {(c.participant_id, c.question_id): c for c in grid.cells}
    qpages = _chunks(grid.questions, QUESTIONS_PER_SLIDE)
    rpages = _chunks(grid.participants, ROWS_PER_SLIDE)
    total = len(qpages) * len(rpages)
    n = 0
    for rp in rpages:
        for qp in qpages:
            n += 1
            s = deck.slide()
            deck.frame(s, "Participant overview", "Participant × question" + (f" ({n}/{total})" if total > 1 else ""))
            rows, cols = len(rp) + 1, len(qp) + 1
            avail_w = W - 2 * MARGIN
            first_w = 2.1
            gt = s.shapes.add_table(rows, cols, Inches(MARGIN), Inches(1.7), Inches(avail_w),
                                    Inches(0.5 + 0.7 * len(rp)))
            tbl = gt.table
            tbl.columns[0].width = Inches(first_w)
            for ci in range(1, cols):
                tbl.columns[ci].width = Inches((avail_w - first_w) / (cols - 1))
            tbl.rows[0].height = Inches(0.5)
            for ri in range(1, rows):
                tbl.rows[ri].height = Inches(0.7)

            def put(cell, text, size, *, bold=False, color=INK, fill=WHITE, italic=False):
                cell.fill.solid()
                cell.fill.fore_color.rgb = fill
                cell.margin_left = cell.margin_right = Inches(0.07)
                cell.margin_top = cell.margin_bottom = Inches(0.04)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                tf = cell.text_frame
                tf.word_wrap = True
                p = tf.paragraphs[0]
                r = p.add_run()
                r.text = text
                r.font.name, r.font.size, r.font.bold, r.font.italic = FONT, Pt(size), bold, italic
                r.font.color.rgb = color

            put(tbl.cell(0, 0), "Participant", 11, bold=True, color=WHITE, fill=INK)
            for ci, q in enumerate(qp, start=1):
                idx = next(k for k, qq in enumerate(grid.questions, start=1) if qq.id == q.id)
                put(tbl.cell(0, ci), f"Q{idx}: {clip(q.text, 38)}", 10, bold=True, color=WHITE, fill=INK)
            for ri, p in enumerate(rp, start=1):
                shade = LIGHT if ri % 2 == 0 else WHITE
                put(tbl.cell(ri, 0), f"{clip(p.label, 28)}\n{clip(p.transcript_title, 28)}", 10, bold=True, fill=shade)
                for ci, q in enumerate(qp, start=1):
                    c = cells.get((p.id, q.id))
                    if c and c.status == "answered" and c.summary:
                        put(tbl.cell(ri, ci), clip(c.summary, CELL_CHARS), 9, fill=shade)
                    else:
                        put(tbl.cell(ri, ci), "Not discussed", 9, color=MUTED, italic=True, fill=shade)
            if not rp:
                deck.text(s, MARGIN, 4.0, avail_w, 0.5, "No participant turns found.", 16, italic=True, color=MUTED)

    # 5. appendix
    s = deck.slide()
    deck.frame(s, "Method note", "Appendix")
    if rep.mode == "extractive":
        how = ("Extractive mode (no AI): each cell shows the participant's most relevant turn rather than "
               "an AI-written summary.")
    else:
        how = f"Summaries and key points were written by {ai}" + (f" ({rep.model})" if rep.model else "") + "."
    titles = sorted({p.transcript_title for p in grid.participants})
    note = "\n".join([
        f"•  Interviews included: {n_int} ({clip(', '.join(titles), 300) or '—'})",
        f"•  Participants: {n_part}; research questions: {len(rep.questions)}.",
        f"•  Analysis mode: {how}",
        "•  Every quote in this deck is verbatim from the transcript" + (" (apart from masked personal data)" if masked else "")
        + " and linked to its original speaker turn in Qual Engine; quotes are never generated or edited.",
        "•  Moderator turns are excluded from participant analysis.",
        *(["•  Personal data masked (UU PDP): names, phone numbers, ID numbers, emails and similar details "
           "are replaced by placeholders; speakers are shown as Moderator / Participant n."] if masked else []),
        f"•  Generated {date}.",
    ])
    deck.text(s, MARGIN, 1.9, W - 2 * MARGIN, 4.8, note, 16, fit=16)
    return deck.bytes()
