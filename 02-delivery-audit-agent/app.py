"""Streamlit UI for the Delivery Audit Agent."""

import io
import os
import sys
from datetime import datetime
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

# Load .env
load_dotenv(Path(__file__).parent / ".env")

# Ensure agents package is importable when running from project root
sys.path.insert(0, str(Path(__file__).parent))

from agents import OrchestratorAgent

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Delivery Audit Agent",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_text(uploaded_file) -> str:
    """Extract text from a .txt or .pdf uploaded file."""
    if uploaded_file is None:
        return ""
    name = uploaded_file.name.lower()
    if name.endswith(".pdf"):
        try:
            import PyPDF2  # noqa: PLC0415
            reader = PyPDF2.PdfReader(io.BytesIO(uploaded_file.read()))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            st.error(f"Failed to parse PDF: {exc}")
            return ""
    return uploaded_file.read().decode("utf-8", errors="replace")


def _score_color(score: float) -> str:
    if score >= 80:
        return "#2ecc71"   # green
    if score >= 60:
        return "#f39c12"   # yellow/amber
    return "#e74c3c"       # red


def _score_label(score: float) -> str:
    if score >= 80:
        return "GOOD"
    if score >= 60:
        return "NEEDS ATTENTION"
    return "CRITICAL"


STATUS_ICON = {"pass": "✅", "partial": "⚠️", "fail": "❌"}
STATUS_COLOR = {"pass": "#2ecc71", "fail": "#e74c3c", "partial": "#f39c12"}


def _render_checklist_column(title: str, result: dict):
    """Render a single document review column."""
    score = result.get("score", 0.0)
    color = _score_color(score)
    items = result.get("items", [])
    error = result.get("error")

    st.markdown(f"### {title}")
    st.markdown(
        f"<div style='font-size:2rem;font-weight:bold;color:{color};'>"
        f"{score:.1f}<span style='font-size:1rem;color:#888;'>/100</span></div>",
        unsafe_allow_html=True,
    )

    if error:
        st.error(f"Agent error: {error}")
        return

    if not items:
        st.info("No results yet.")
        return

    for item in items:
        status = item.get("status", "fail")
        icon = STATUS_ICON.get(status, "?")
        clr = STATUS_COLOR.get(status, "#888")
        name = item.get("item_name", "Unknown")
        notes = item.get("notes", "")
        st.markdown(
            f"<div style='padding:6px 0;border-bottom:1px solid #333;'>"
            f"<span style='font-size:1.1rem;'>{icon}</span> "
            f"<span style='color:{clr};font-weight:600;'>{name}</span><br>"
            f"<span style='color:#aaa;font-size:0.82rem;margin-left:1.8rem;'>{notes}</span>"
            f"</div>",
            unsafe_allow_html=True,
        )


def _load_sample(filename: str) -> str:
    path = Path(__file__).parent / "data" / filename
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


def _safe(text: str) -> str:
    """Replace Unicode characters unsupported by Helvetica with ASCII equivalents."""
    replacements = {
        "\u2014": "-", "\u2013": "-",   # em dash, en dash
        "\u2018": "'", "\u2019": "'",   # smart single quotes
        "\u201c": '"', "\u201d": '"',   # smart double quotes
        "\u2022": "-",                  # bullet
        "\u2026": "...",                # ellipsis
        "\u00e9": "e", "\u00e8": "e",  # accented e
        "\u00e0": "a", "\u00e2": "a",  # accented a
        "\u00f4": "o", "\u00ee": "i",  # accented o, i
        "\u00fb": "u", "\u00fc": "u",  # accented u
        "\u00df": "ss",                 # sharp s
        "\u00b0": "deg",               # degree
        "\u2265": ">=", "\u2264": "<=",# comparison arrows
        "\u00d7": "x",                  # multiplication sign
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    # Drop anything still outside latin-1
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _generate_pdf(result: dict) -> bytes:
    """Generate a PDF audit report and return it as bytes."""
    from fpdf import FPDF  # noqa: PLC0415

    STATUS_MARK = {"pass": "[PASS]", "partial": "[PARTIAL]", "fail": "[FAIL]"}
    STATUS_RGB = {
        "pass": (46, 204, 113),
        "partial": (243, 156, 18),
        "fail": (231, 76, 60),
    }

    overall = result.get("overall_score", 0.0)
    if overall >= 80:
        overall_rgb = (46, 204, 113)
        overall_label = "GOOD"
    elif overall >= 60:
        overall_rgb = (243, 156, 18)
        overall_label = "NEEDS ATTENTION"
    else:
        overall_rgb = (231, 76, 60)
        overall_label = "CRITICAL"

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # ── Title ─────────────────────────────────────────────────────────────────
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(30, 30, 30)
    pdf.cell(0, 12, "Delivery Audit Report", new_x="LMARGIN", new_y="NEXT", align="C")

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(120, 120, 120)
    pdf.cell(0, 6, f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M')}", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(4)

    # ── Overall score box ─────────────────────────────────────────────────────
    pdf.set_fill_color(*overall_rgb)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 28)
    pdf.cell(0, 14, f"Overall Score: {overall:.1f}/100  |  {overall_label}", new_x="LMARGIN", new_y="NEXT", align="C", fill=True)
    pdf.ln(6)

    # ── Per-document score summary ────────────────────────────────────────────
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(30, 30, 30)
    pdf.cell(0, 8, "Document Scores", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(200, 200, 200)
    pdf.line(pdf.get_x(), pdf.get_y(), pdf.get_x() + 190, pdf.get_y())
    pdf.ln(2)

    for label, key in [("Statement of Work", "sow_score"), ("Project Plan", "plan_score"), ("Risk Register", "risk_score")]:
        score = result.get(key, 0.0)
        rgb = (46, 204, 113) if score >= 80 else (243, 156, 18) if score >= 60 else (231, 76, 60)
        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(60, 60, 60)
        pdf.cell(110, 7, f"  {label}")
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(*rgb)
        pdf.cell(0, 7, f"{score:.1f}/100", new_x="LMARGIN", new_y="NEXT", align="R")
    pdf.ln(4)

    # ── Checklist sections ────────────────────────────────────────────────────
    sections = [
        ("Statement of Work", result.get("sow_result", {})),
        ("Project Plan", result.get("plan_result", {})),
        ("Risk Register", result.get("risk_result", {})),
    ]

    for section_title, sec_result in sections:
        items = sec_result.get("items", [])
        if not items:
            continue

        pdf.set_font("Helvetica", "B", 13)
        pdf.set_text_color(30, 30, 30)
        pdf.cell(0, 8, section_title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(200, 200, 200)
        pdf.line(pdf.get_x(), pdf.get_y(), pdf.get_x() + 190, pdf.get_y())
        pdf.ln(2)

        for item in items:
            status = item.get("status", "fail")
            name = _safe(item.get("item_name", ""))
            notes = _safe(item.get("notes", ""))
            mark = STATUS_MARK.get(status, "[?]")
            rgb = STATUS_RGB.get(status, (100, 100, 100))

            pdf.set_x(pdf.l_margin)
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(*rgb)
            pdf.cell(22, 6, mark)
            pdf.set_text_color(30, 30, 30)
            pdf.set_font("Helvetica", "B", 10)
            pdf.cell(0, 6, name, new_x="LMARGIN", new_y="NEXT")

            if notes:
                pdf.set_x(pdf.l_margin + 22)
                pdf.set_font("Helvetica", "", 9)
                pdf.set_text_color(100, 100, 100)
                pdf.multi_cell(pdf.epw - 22, 5, notes, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)

        pdf.ln(3)

    # ── Critical failures ─────────────────────────────────────────────────────
    failures = result.get("critical_failures", [])
    if failures:
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_text_color(231, 76, 60)
        pdf.cell(0, 8, f"Critical Failures ({len(failures)})", new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(231, 76, 60)
        pdf.line(pdf.get_x(), pdf.get_y(), pdf.get_x() + 190, pdf.get_y())
        pdf.ln(2)

        for failure in failures:
            pdf.set_x(pdf.l_margin)
            pdf.set_font("Helvetica", "", 9)
            pdf.set_text_color(60, 60, 60)
            pdf.multi_cell(pdf.epw, 5, _safe(f"- {failure}"), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

    # ── Executive summary ─────────────────────────────────────────────────────
    summary = result.get("executive_summary", "")
    if summary:
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_text_color(30, 30, 30)
        pdf.cell(0, 8, "Executive Summary", new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(200, 200, 200)
        pdf.line(pdf.get_x(), pdf.get_y(), pdf.get_x() + 190, pdf.get_y())
        pdf.ln(2)

        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(50, 50, 50)
        # Strip markdown headers (##) and sanitize for latin-1
        clean_summary = _safe("\n".join(
            line.lstrip("#").strip() if line.startswith("#") else line
            for line in summary.splitlines()
        ))
        pdf.multi_cell(pdf.epw, 6, clean_summary, new_x="LMARGIN", new_y="NEXT")

    # ── Footer ────────────────────────────────────────────────────────────────
    pdf.set_y(-15)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(160, 160, 160)
    pdf.cell(0, 10, "Delivery Audit Agent  |  Powered by Claude Haiku  |  Anthropic API", align="C")

    return bytes(pdf.output())


# ── UI Layout ─────────────────────────────────────────────────────────────────

st.title("📋 Delivery Audit Agent")
st.markdown(
    "Upload your project delivery documents (or use the sample files) and run an AI-powered "
    "multi-agent audit to validate compliance against best-practice checklists."
)

# ── File Upload Section ───────────────────────────────────────────────────────
st.markdown("---")
st.subheader("1. Upload Documents")

col_up1, col_up2, col_up3 = st.columns(3)

with col_up1:
    st.markdown("**Statement of Work (SoW)**")
    sow_file = st.file_uploader("Upload SoW", type=["txt", "pdf"], key="sow_upload", label_visibility="collapsed")
    use_sample_sow = st.checkbox("Use sample SoW", value=True, key="sample_sow")

with col_up2:
    st.markdown("**Project Plan**")
    plan_file = st.file_uploader("Upload Project Plan", type=["txt", "pdf"], key="plan_upload", label_visibility="collapsed")
    use_sample_plan = st.checkbox("Use sample Project Plan", value=True, key="sample_plan")

with col_up3:
    st.markdown("**Risk Register**")
    risk_file = st.file_uploader("Upload Risk Register", type=["txt", "pdf"], key="risk_upload", label_visibility="collapsed")
    use_sample_risk = st.checkbox("Use sample Risk Register", value=True, key="sample_risk")

# Resolve document content
sow_content = _load_sample("sample_sow.txt") if use_sample_sow else _extract_text(sow_file)
plan_content = _load_sample("sample_project_plan.txt") if use_sample_plan else _extract_text(plan_file)
risk_content = _load_sample("sample_risk_register.txt") if use_sample_risk else _extract_text(risk_file)

# Validation
missing = []
if not sow_content.strip():
    missing.append("Statement of Work")
if not plan_content.strip():
    missing.append("Project Plan")
if not risk_content.strip():
    missing.append("Risk Register")

if missing:
    st.warning(f"Missing documents: {', '.join(missing)}. Please upload or enable sample files.")

# ── Run Button ────────────────────────────────────────────────────────────────
st.markdown("---")
st.subheader("2. Run Audit")

run_button = st.button(
    "🚀 Run Audit",
    type="primary",
    disabled=bool(missing),
    use_container_width=True,
)

if run_button:
    status_placeholder = st.empty()
    progress_messages = []

    def progress_callback(msg: str):
        progress_messages.append(msg)
        status_placeholder.info("\n".join(f"► {m}" for m in progress_messages[-5:]))

    with st.spinner("Running parallel agent audit…"):
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        orchestrator = OrchestratorAgent(api_key=api_key)
        try:
            audit_result = orchestrator.run_audit(
                sow_content=sow_content,
                plan_content=plan_content,
                risk_content=risk_content,
                progress_callback=progress_callback,
            )
            st.session_state["audit_result"] = audit_result
        except Exception as exc:
            st.error(f"Audit failed: {exc}")
            st.stop()

    status_placeholder.empty()
    st.success("Audit complete!")

# ── Results Section ───────────────────────────────────────────────────────────
if "audit_result" in st.session_state:
    result = st.session_state["audit_result"]

    st.markdown("---")
    st.subheader("3. Audit Results")

    col1, col2, col3 = st.columns(3)
    with col1:
        _render_checklist_column("📄 Statement of Work", result.get("sow_result", {}))
    with col2:
        _render_checklist_column("📅 Project Plan", result.get("plan_result", {}))
    with col3:
        _render_checklist_column("⚠️ Risk Register", result.get("risk_result", {}))

    # ── Overall Score ─────────────────────────────────────────────────────────
    st.markdown("---")
    overall = result.get("overall_score", 0.0)
    color = _score_color(overall)
    label = _score_label(overall)

    st.markdown("### Overall Audit Score")
    score_col, summary_col = st.columns([1, 3])

    with score_col:
        st.markdown(
            f"<div style='text-align:center;padding:20px;border-radius:12px;"
            f"background:{color}22;border:3px solid {color};'>"
            f"<div style='font-size:4rem;font-weight:900;color:{color};'>{overall:.1f}</div>"
            f"<div style='font-size:1.5rem;font-weight:700;color:{color};'>/100</div>"
            f"<div style='font-size:1rem;color:{color};margin-top:8px;'>{label}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

    with summary_col:
        # Critical failures
        failures = result.get("critical_failures", [])
        if failures:
            st.markdown(f"**❌ Critical Failures ({len(failures)})**")
            for f in failures:
                st.markdown(f"- {f}")
        else:
            st.markdown("**✅ No critical failures identified.**")

    # ── Executive Summary ─────────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("📋 Executive Summary")
    summary = result.get("executive_summary", "")
    if summary:
        st.markdown(summary)
    else:
        st.info("No executive summary available.")

    if result.get("error"):
        st.error(f"Validation error: {result['error']}")

    # ── Download PDF ──────────────────────────────────────────────────────────
    st.markdown("---")
    try:
        pdf_bytes = _generate_pdf(result)
        filename = f"audit_report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
        st.download_button(
            label="Download PDF Report",
            data=pdf_bytes,
            file_name=filename,
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )
    except Exception as exc:
        st.error(f"Could not generate PDF: {exc}")

# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown(
    "<div style='text-align:center;color:#555;font-size:0.8rem;'>"
    "Delivery Audit Agent · Powered by Claude Haiku · Anthropic API"
    "</div>",
    unsafe_allow_html=True,
)
