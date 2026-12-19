import base64
import html
import io
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
import pymupdf

from app.core.config import get_settings
from app.models.models import LectureNote, Subject, VideoLecture


CATEGORY_STYLES: Dict[str, Dict[str, str]] = {
    "formula": {
        "label": "FORMULA",
        "accent": "#4f46e5",
        "bg": "#eef2ff",
        "pill_bg": "#4f46e5",
        "pill_fg": "#ffffff",
        "formula_bg": "#e0e7ff",
        "formula_fg": "#1e1b4b",
    },
    "trick": {
        "label": "SHORT TRICK",
        "accent": "#d97706",
        "bg": "#fffbeb",
        "pill_bg": "#d97706",
        "pill_fg": "#ffffff",
        "formula_bg": "#fef3c7",
        "formula_fg": "#78350f",
    },
    "remember": {
        "label": "MUST REMEMBER",
        "accent": "#059669",
        "bg": "#ecfdf5",
        "pill_bg": "#059669",
        "pill_fg": "#ffffff",
        "formula_bg": "#d1fae5",
        "formula_fg": "#064e3b",
    },
    "trap": {
        "label": "COMMON TRAP",
        "accent": "#e11d48",
        "bg": "#fff1f2",
        "pill_bg": "#e11d48",
        "pill_fg": "#ffffff",
        "formula_bg": "#ffe4e6",
        "formula_fg": "#881337",
    },
    "comparison": {
        "label": "CHEAT RULE",
        "accent": "#0284c7",
        "bg": "#f0f9ff",
        "pill_bg": "#0284c7",
        "pill_fg": "#ffffff",
        "formula_bg": "#e0f2fe",
        "formula_fg": "#0c4a6e",
    },
}

_LATEX_REPLACEMENTS = [
    (r"\\implies", "⇒"),
    (r"\\iff", "⇔"),
    (r"\\to", "→"),
    (r"\\leftarrow", "←"),
    (r"\\Rightarrow", "⇒"),
    (r"\\leq?", "≤"),
    (r"\\geq?", "≥"),
    (r"\\neq", "≠"),
    (r"\\approx", "≈"),
    (r"\\equiv", "≡"),
    (r"\\times", "×"),
    (r"\\cdot", "·"),
    (r"\\div", "÷"),
    (r"\\pm", "±"),
    (r"\\infty", "∞"),
    (r"\\emptyset", "∅"),
    (r"\\subseteq", "⊆"),
    (r"\\supseteq", "⊇"),
    (r"\\subsetneq", "⊊"),
    (r"\\subset", "⊂"),
    (r"\\cup", "∪"),
    (r"\\cap", "∩"),
    (r"\\in", "∈"),
    (r"\\notin", "∉"),
    (r"\\forall", "∀"),
    (r"\\exists", "∃"),
    (r"\\neg", "¬"),
    (r"\\land", "∧"),
    (r"\\lor", "∨"),
    (r"\\oplus", "⊕"),
    (r"\\sum", "∑"),
    (r"\\prod", "∏"),
    (r"\\int", "∫"),
    (r"\\bowtie", "⋈"),
    (r"\\lceil", "⌈"),
    (r"\\rceil", "⌉"),
    (r"\\lfloor", "⌊"),
    (r"\\rfloor", "⌋"),
    (r"\\alpha", "α"),
    (r"\\beta", "β"),
    (r"\\gamma", "γ"),
    (r"\\epsilon", "ε"),
    (r"\\eta", "η"),
    (r"\\theta", "θ"),
    (r"\\Theta", "Θ"),
    (r"\\Sigma", "Σ"),
    (r"\\Omega", "Ω"),
    (r"\\lambda", "λ"),
    (r"\\mu", "μ"),
    (r"\\sigma", "σ"),
    (r"\\pi", "π"),
    (r"\\phi", "φ"),
    (r"\\circ", "∘"),
    (r"\\deg", "deg"),
    (r"\\det", "det"),
    (r"\\lim", "lim"),
    (r"\\sin", "sin"),
    (r"\\log", "log"),
    (r"\\ln", "ln"),
    (r"\\min", "min"),
    (r"\\max", "max"),
    (r"\\left", ""),
    (r"\\right", ""),
    (r"\\mathbb\{([A-Za-z]+)\}", r"\1"),
    (r"\\#", "#"),
    (r"\\,", " "),
    (r"\\;", " "),
]


def _format_hms(seconds: int) -> str:
    s = max(0, int(seconds))
    h = s // 3600
    m = (s % 3600) // 60
    sec = s % 60
    return f"{h:02d}:{m:02d}:{sec:02d}"


def _clean_latex_expr(expr: str) -> str:
    txt = expr
    # Convert \frac{a}{b} -> (a)/(b) (multi-pass for simple nested expressions)
    for _ in range(3):
        txt = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", txt)
    # Convert \binom{n}{k} -> C(n,k)
    txt = re.sub(r"\\binom\{([^{}]+)\}\{([^{}]+)\}", r"C(\1,\2)", txt)
    # Convert \sqrt{x} -> √(x)
    txt = re.sub(r"\\sqrt\{([^{}]+)\}", r"√(\1)", txt)
    # Convert \overline{L} -> L'
    txt = re.sub(r"\\overline\{([^{}]+)\}", r"\1'", txt)
    # Convert \text{...} or \bmod -> plain text
    txt = re.sub(r"\\text\{([^{}]+)\}", r"\1", txt)
    txt = txt.replace(r"\bmod", "mod").replace(r"\dots", "…")
    for pat, rep in _LATEX_REPLACEMENTS:
        txt = re.sub(pat, rep, txt)
    # Convert braced ^{...} / _{...} and single-token ^x / _x into non-colliding markers
    txt = re.sub(r"\^\{([^{}]+)\}", r"@@SUP@@\1@@/SUP@@", txt)
    txt = re.sub(r"_\{([^{}]+)\}", r"@@SUB@@\1@@/SUB@@", txt)
    txt = re.sub(r"\^([A-Za-z0-9+\-*'])", r"@@SUP@@\1@@/SUP@@", txt)
    txt = re.sub(r"_([A-Za-z0-9+\-*])", r"@@SUB@@\1@@/SUB@@", txt)
    txt = txt.replace("{", "").replace("}", "").replace("\\", "")
    return txt


def _render_rich_text_to_html(raw: str) -> str:
    """Convert markdown bold, inline code, and $...$ math into clean HTML for PDF Story."""
    if not raw:
        return ""

    # Process $$...$$ and $...$ math expressions first using placeholders
    math_tokens: List[str] = []

    def _stash_math(match: re.Match) -> str:
        cleaned = _clean_latex_expr(match.group(1))
        escaped = html.escape(cleaned)
        escaped = escaped.replace("@@SUP@@", "<sup>").replace("@@/SUP@@", "</sup>")
        escaped = escaped.replace("@@SUB@@", "<sub>").replace("@@/SUB@@", "</sub>")
        idx = len(math_tokens)
        math_tokens.append(f'<span style="font-weight:600;color:#1e1b4b;">{escaped}</span>')
        return f"@@MATH{idx}@@"

    text = re.sub(r"\$\$([\s\S]+?)\$\$", _stash_math, raw)
    text = re.sub(r"\$([^$\n]+?)\$", _stash_math, text)

    text = html.escape(text)
    # **bold**
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    # `code`
    text = re.sub(
        r"`([^`]+)`",
        r'<span style="font-family:monospace;background-color:#e2e8f0;padding:1px 4px;border-radius:3px;">\1</span>',
        text,
    )
    # Restore math tokens
    for idx, token_html in enumerate(math_tokens):
        text = text.replace(f"@@MATH{idx}@@", token_html)

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) <= 1:
        return lines[0] if lines else ""
    return "<br/>".join(lines)


def _build_note_image_block(image_url: Optional[str]) -> str:
    if not image_url or not image_url.startswith("/media/"):
        return ""
    settings = get_settings()
    rel = image_url.removeprefix("/media/").lstrip("/\\")
    img_path = Path(settings.MEDIA_DIR) / rel
    if not img_path.exists() or not img_path.is_file():
        return ""
    try:
        b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
        return (
            '<div style="margin-top:6px;">'
            f'<img src="data:image/jpeg;base64,{b64}" style="width:260pt;border:1px solid #cbd5e1;" />'
            "</div>"
        )
    except Exception:
        return ""


def build_lecture_notes_pdf(
    lecture: VideoLecture,
    subject: Subject,
    notes: List[LectureNote],
    scope_label: str = "Complete Lecture Notes",
) -> bytes:
    """Render colorful, structured GATE CS short notes into a multi-page PDF."""
    counts = {k: 0 for k in CATEGORY_STYLES}
    for n in notes:
        if n.category in counts:
            counts[n.category] += 1

    cards_html: List[str] = []
    for n in notes:
        style = CATEGORY_STYLES.get(n.category, CATEGORY_STYLES["remember"])
        ts_str = _format_hms(n.timestamp_seconds)
        star_badge = (
            '<span style="color:#b45309;font-size:8pt;font-weight:bold;">★ PINNED &nbsp;</span>'
            if n.is_starred
            else ""
        )
        formula_block = ""
        if n.highlight_formula:
            formula_html = _render_rich_text_to_html(n.highlight_formula)
            formula_block = (
                f'<div style="background-color:{style["formula_bg"]};color:{style["formula_fg"]};'
                f'padding:6px 9px;margin:5px 0;font-size:9.3pt;">'
                f'<strong>Key Rule / Formula:</strong> {formula_html}</div>'
            )

        body_html = _render_rich_text_to_html(n.content)
        img_block = _build_note_image_block(getattr(n, "image_url", None))
        cards_html.append(
            f"""
            <div style="border-left:5px solid {style['accent']};background-color:{style['bg']};padding:9px 12px;">
              <div style="margin-bottom:3px;font-size:8pt;">
                <span style="color:{style['accent']};font-weight:bold;letter-spacing:0.4px;">[{style['label']}]</span>
                &nbsp;&nbsp;
                <span style="color:#334155;font-family:monospace;font-weight:bold;">@{ts_str}</span>
                &nbsp;&nbsp;{star_badge}
                <span style="color:#475569;font-weight:bold;">{html.escape(n.topic_name)}</span>
              </div>
              <div style="font-size:11pt;font-weight:bold;color:#0f172a;margin:2px 0 4px 0;">
                {html.escape(n.title)}
              </div>
              {formula_block}
              <div style="font-size:9.2pt;color:#1e293b;line-height:1.45;">
                {body_html}
              </div>
              {img_block}
            </div>
            """
        )

    if not cards_html:
        cards_html.append(
            '<div style="padding:18px;background-color:#f8fafc;border:1px solid #cbd5e1;">'
            'No short notes matched the selected filter/timestamp yet.</div>'
        )

    generated_date = datetime.now(timezone.utc).strftime("%d %b %Y")
    header_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8"/>
      <style>
        body {{ font-family: sans-serif; color: #0f172a; margin: 0; padding: 0; }}
      </style>
    </head>
    <body>
      <div style="background-color:#312e81;color:#ffffff;padding:14px 16px;margin-bottom:10px;">
        <div style="font-size:8.5pt;color:#c7d2fe;font-weight:bold;letter-spacing:1px;">
          GATE CS ARENA 2027 • HIGH-YIELD SHORT NOTES CHEATSHEET
        </div>
        <div style="font-size:16pt;font-weight:bold;margin:4px 0;color:#ffffff;">
          [{html.escape(subject.code)}] {html.escape(lecture.title)}
        </div>
        <div style="font-size:9pt;color:#e0e7ff;">
          Subject: {html.escape(subject.name)} &nbsp;|&nbsp;
          Instructor: {html.escape(lecture.instructor or "GATE CS Faculty")} &nbsp;|&nbsp;
          Scope: {html.escape(scope_label)} &nbsp;|&nbsp;
          {generated_date}
        </div>
      </div>

      <table style="width:100%;border-collapse:collapse;margin-bottom:8px;">
        <tr>
          <td style="background-color:#eef2ff;color:#3730a3;padding:6px;text-align:center;font-size:8.5pt;font-weight:bold;border:1px solid #c7d2fe;">
            Formulas: {counts['formula']}
          </td>
          <td style="background-color:#fffbeb;color:#92400e;padding:6px;text-align:center;font-size:8.5pt;font-weight:bold;border:1px solid #fde68a;">
            Short Tricks: {counts['trick']}
          </td>
          <td style="background-color:#ecfdf5;color:#065f46;padding:6px;text-align:center;font-size:8.5pt;font-weight:bold;border:1px solid #a7f3d0;">
            Remember: {counts['remember']}
          </td>
          <td style="background-color:#fff1f2;color:#9f1239;padding:6px;text-align:center;font-size:8.5pt;font-weight:bold;border:1px solid #fecdd3;">
            Traps: {counts['trap']}
          </td>
          <td style="background-color:#f0f9ff;color:#075985;padding:6px;text-align:center;font-size:8.5pt;font-weight:bold;border:1px solid #bae6fd;">
            Rules: {counts['comparison']}
          </td>
        </tr>
      </table>
    </body>
    </html>
    """

    mediabox = pymupdf.paper_rect("a4")
    margin_x = 32
    top_y = 32
    bottom_y = mediabox.height - 38
    card_gap = 9

    def _wrap_card_doc(inner_html: str) -> str:
        return (
            "<!DOCTYPE html><html><head><meta charset='utf-8'/>"
            "<style>body{font-family:sans-serif;color:#0f172a;margin:0;padding:0;}</style>"
            f"</head><body>{inner_html}</body></html>"
        )

    buf = io.BytesIO()
    writer = pymupdf.DocumentWriter(buf)
    dev = writer.begin_page(mediabox)
    cursor_y = top_y

    # Render banner + stats summary
    header_story = pymupdf.Story(html=header_html)
    header_rect = pymupdf.Rect(margin_x, cursor_y, mediabox.width - margin_x, bottom_y)
    _, filled_header = header_story.place(header_rect)
    header_story.draw(dev)
    cursor_y = filled_header[3] + 10

    # Render each note card atomically so cards never split across pages and stay 100% full width
    for card_html in cards_html:
        doc_html = _wrap_card_doc(card_html)
        card_story = pymupdf.Story(html=doc_html)
        avail_rect = pymupdf.Rect(margin_x, cursor_y, mediabox.width - margin_x, bottom_y)
        more, filled_card = card_story.place(avail_rect)

        # If card didn't fit in remaining space and we aren't already at top of a page, move to next page
        if more and cursor_y > top_y + 10:
            writer.end_page()
            dev = writer.begin_page(mediabox)
            cursor_y = top_y
            card_story = pymupdf.Story(html=doc_html)
            avail_rect = pymupdf.Rect(margin_x, cursor_y, mediabox.width - margin_x, bottom_y)
            more, filled_card = card_story.place(avail_rect)

        card_story.draw(dev)
        while more:
            writer.end_page()
            dev = writer.begin_page(mediabox)
            cursor_y = top_y
            avail_rect = pymupdf.Rect(margin_x, cursor_y, mediabox.width - margin_x, bottom_y)
            more, filled_card = card_story.place(avail_rect)
            card_story.draw(dev)

        cursor_y = filled_card[3] + card_gap

    writer.end_page()
    writer.close()

    # Stamp clean footer page numbers using pymupdf
    raw_bytes = buf.getvalue()
    doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
    total_pages = len(doc)
    for idx, page in enumerate(doc, start=1):
        footer_rect = pymupdf.Rect(32, mediabox.height - 28, mediabox.width - 32, mediabox.height - 10)
        page.insert_textbox(
            footer_rect,
            f"GATE CS ARENA 2027 | {subject.code}: {lecture.title} - Page {idx} of {total_pages}",
            fontsize=8,
            color=(0.39, 0.45, 0.55),
            align=pymupdf.TEXT_ALIGN_CENTER,
        )
    out_bytes = doc.tobytes(deflate=True)
    doc.close()
    return out_bytes
