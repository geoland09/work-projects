"""
pdf_export.py — converts a Markdown learning plan to a styled PDF using fpdf2.

Usage:
    from utils.pdf_export import export_plan_to_pdf
    pdf_path = export_plan_to_pdf(markdown_text, output_path)
"""

from __future__ import annotations

import re
from pathlib import Path

from fpdf import FPDF, XPos, YPos

# ---------------------------------------------------------------------------
# Colour palette
# ---------------------------------------------------------------------------
C_PRIMARY   = (37,  99, 235)   # blue-600
C_ACCENT    = (16, 185, 129)   # emerald-500
C_DARK      = (17,  24,  39)   # gray-900
C_MID       = (75,  85,  99)   # gray-600
C_LIGHT     = (243, 244, 246)  # gray-100
C_WHITE     = (255, 255, 255)
C_WEEK_BG   = (239, 246, 255)  # blue-50
C_TIP_BG    = (236, 253, 245)  # emerald-50


# ---------------------------------------------------------------------------
# PDF class
# ---------------------------------------------------------------------------
class LearningPlanPDF(FPDF):

    def header(self):
        # Thin top bar
        self.set_fill_color(*C_PRIMARY)
        self.rect(0, 0, 210, 4, "F")

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(*C_MID)
        self.cell(0, 6, f"Learning Plan Agent  |  Page {self.page_no()}", align="C")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _set_color(self, rgb: tuple[int, int, int]) -> None:
        self.set_text_color(*rgb)

    def _rule(self, color: tuple[int, int, int] = C_LIGHT, thickness: float = 0.3) -> None:
        self.set_draw_color(*color)
        self.set_line_width(thickness)
        self.line(14, self.get_y(), 196, self.get_y())
        self.ln(3)

    def _h1(self, text: str) -> None:
        self.set_font("Helvetica", "B", 20)
        self._set_color(C_PRIMARY)
        self.multi_cell(0, 10, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1)

    def _h2(self, text: str) -> None:
        self.ln(3)
        # Colored left bar
        x, y = self.get_x(), self.get_y()
        self.set_fill_color(*C_PRIMARY)
        self.rect(14, y, 3, 7, "F")
        self.set_x(19)
        self.set_font("Helvetica", "B", 13)
        self._set_color(C_DARK)
        self.multi_cell(0, 7, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(2)

    def _h3(self, text: str, bg: tuple | None = C_WEEK_BG) -> None:
        self.ln(2)
        if bg:
            self.set_fill_color(*bg)
            w = self.epw
            # measure height roughly
            self.set_font("Helvetica", "B", 11)
            self.set_fill_color(*bg)
            self.set_x(14)
            self.cell(w, 7, text, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        else:
            self.set_font("Helvetica", "B", 11)
            self._set_color(C_DARK)
            self.multi_cell(0, 6, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1)

    def _body(self, text: str) -> None:
        self.set_font("Helvetica", "", 10)
        self._set_color(C_MID)
        self.multi_cell(0, 5.5, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def _bullet(self, text: str, indent: int = 6) -> None:
        self.set_font("Helvetica", "", 10)
        self._set_color(C_MID)
        self.set_x(14 + indent)
        # bullet symbol
        self.set_font("Helvetica", "B", 10)
        self._set_color(C_PRIMARY)
        self.cell(5, 5.5, "-")
        self.set_font("Helvetica", "", 10)
        self._set_color(C_MID)
        self.multi_cell(self.epw - indent - 5, 5.5, text,
                        new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def _tip(self, number: int, text: str) -> None:
        self.ln(2)
        self.set_fill_color(*C_TIP_BG)
        # draw a filled rounded-ish rect manually (fpdf2 doesn't do rounded)
        x, y = self.get_x(), self.get_y()
        # number badge
        self.set_fill_color(*C_ACCENT)
        self.set_font("Helvetica", "B", 10)
        self._set_color(C_WHITE)
        self.set_x(14)
        self.cell(8, 8, str(number), align="C", fill=True,
                  new_x=XPos.RIGHT, new_y=YPos.TOP)
        # tip text
        self.set_fill_color(*C_TIP_BG)
        self.set_font("Helvetica", "", 10)
        self._set_color(C_DARK)
        self.set_x(24)
        self.multi_cell(self.epw - 10, 5.5, text, fill=True,
                        new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1)

    def _table_row(self, label: str, value: str, shaded: bool = False) -> None:
        self.set_font("Helvetica", "B", 10)
        self._set_color(C_DARK)
        if shaded:
            self.set_fill_color(*C_LIGHT)
        else:
            self.set_fill_color(*C_WHITE)
        col1 = 60
        col2 = self.epw - col1
        self.set_x(14)
        self.cell(col1, 7, label, fill=True, border=0)
        self.set_font("Helvetica", "", 10)
        self._set_color(C_MID)
        self.cell(col2, 7, value, fill=True, border=0,
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)


# ---------------------------------------------------------------------------
# Markdown parser → PDF
# ---------------------------------------------------------------------------
_EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FFFF"
    "\U00002600-\U000026FF"
    "\U00002700-\U000027BF"
    "\U0001F900-\U0001F9FF]+",
    flags=re.UNICODE,
)

_UNICODE_MAP = str.maketrans({
    "\u2014": "--",   # em dash
    "\u2013": "-",    # en dash
    "\u2018": "'",    # left single quote
    "\u2019": "'",    # right single quote
    "\u201c": '"',    # left double quote
    "\u201d": '"',    # right double quote
    "\u2022": "*",    # bullet
    "\u2192": "->",   # right arrow
    "\u2190": "<-",   # left arrow
    "\u00b7": ".",    # middle dot
    "\u2026": "...",  # ellipsis
    "\u00a0": " ",    # non-breaking space
})

def _strip_emoji(text: str) -> str:
    return _EMOJI_RE.sub("", text).strip()

def _strip_md_bold(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"\1", text)

def _to_latin1(text: str) -> str:
    """Replace known unicode chars with ASCII, then drop anything still outside latin-1."""
    text = text.translate(_UNICODE_MAP)
    return text.encode("latin-1", errors="replace").decode("latin-1")

def _clean(text: str) -> str:
    return _to_latin1(_strip_md_bold(_strip_emoji(text)))


def export_plan_to_pdf(markdown_text: str, output_path: str | Path) -> Path:
    """
    Convert a Markdown learning plan to a styled PDF.

    Args:
        markdown_text: The full Markdown content of the plan.
        output_path: Destination .pdf file path.

    Returns:
        Path to the written PDF file.
    """
    output_path = Path(output_path)
    pdf = LearningPlanPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(14, 16, 14)
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()

    lines = markdown_text.splitlines()
    tip_counter = 0
    in_tips = False
    table_row_idx = 0
    in_table = False
    i = 0

    while i < len(lines):
        raw = lines[i]
        line = raw.strip()

        # ── H1
        if line.startswith("# ") and not line.startswith("## "):
            pdf._h1(_clean(line[2:]))
            i += 1
            continue

        # ── H2
        if line.startswith("## "):
            title = _clean(line[3:])
            in_tips = "tip" in title.lower()
            in_table = False
            pdf._h2(title)
            i += 1
            continue

        # ── H3 (week headers)
        if line.startswith("### "):
            in_table = False
            pdf._h3(_clean(line[4:]))
            i += 1
            continue

        # ── Markdown table rows (| col | col |)
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            # skip separator rows (|---|---|)
            if all(re.match(r"^[-: ]+$", c) for c in cells):
                in_table = True
                table_row_idx = 0
                i += 1
                continue
            if len(cells) >= 2:
                label = _clean(cells[0])
                value = _clean(cells[1])
                if label and value:
                    pdf._table_row(label, value, shaded=(table_row_idx % 2 == 1))
                    table_row_idx += 1
            i += 1
            continue

        # ── Horizontal rule
        if line.startswith("---") and len(line) >= 3 and all(c == "-" for c in line):
            pdf._rule()
            i += 1
            continue

        # ── Bullet / list item
        if line.startswith("- ") or line.startswith("* "):
            text = _clean(line[2:])
            if in_tips and text:
                tip_counter += 1
                pdf._tip(tip_counter, text)
            elif text:
                pdf._bullet(text)
            i += 1
            continue

        # ── Numbered list (tips section)
        m = re.match(r"^\d+\.\s+\*\*(.+?)\*\*", line)
        if m:
            tip_counter += 1
            tip_title = _clean(m.group(1))
            # collect continuation lines
            full_tip = tip_title
            j = i + 1
            while j < len(lines):
                nxt = lines[j].strip()
                if not nxt or nxt.startswith("#") or re.match(r"^\d+\.", nxt):
                    break
                full_tip += "  " + _clean(nxt)
                j += 1
            pdf._tip(tip_counter, full_tip)
            i = j
            continue

        # ── Sub-bullet (indented)
        if line.startswith("  - ") or line.startswith("    - "):
            text = _clean(re.sub(r"^\s+-\s+", "", line))
            if text:
                pdf._bullet(text, indent=12)
            i += 1
            continue

        # ── Bold standalone line (e.g. **Good luck!**)
        if line.startswith("**") and line.endswith("**"):
            pdf.set_font("Helvetica", "B", 11)
            pdf._set_color(C_PRIMARY)
            pdf.multi_cell(0, 6, _clean(line), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            i += 1
            continue

        # ── Empty line
        if not line:
            pdf.ln(2)
            i += 1
            continue

        # ── Default body text
        text = _clean(line)
        if text:
            pdf._body(text)
        i += 1

    pdf.output(str(output_path))
    return output_path
