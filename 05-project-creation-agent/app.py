"""
Streamlit 4-step wizard for the Project Creation Agent.
Run: streamlit run app.py
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

for _p in reversed([Path(__file__).parents[i] for i in range(4)]):
    if (_p / ".env").exists():
        load_dotenv(_p / ".env", override=False)

from agents.review_orchestrator import ReviewOrchestrator
from models.schemas import AccelerateProject

# ── constants ─────────────────────────────────────────────────────────────────
SAMPLE_PDF = Path(__file__).parent / "data" / "sample_sow.pdf"
MASTER_DATA = Path(__file__).parent / "data" / "master_data.json"
OUTPUT_DIR = Path(__file__).parent / "output"

_master: dict = {}
if MASTER_DATA.exists():
    with open(MASTER_DATA) as f:
        _master = json.load(f)

PROJECT_TYPES = _master.get("project_types", [])
FRAMEWORKS = _master.get("delivery_frameworks", [])
LOCATIONS = _master.get("locations", [])


# ── page setup ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Project Creation Agent",
    page_icon="🏗️",
    layout="wide",
)

st.title("🏗️ Project Creation Agent")
st.caption("Powered by AutoGen + Claude Haiku")

# ── session state defaults ────────────────────────────────────────────────────
for key in [
    "step",
    "extracted_data",
    "enriched_data",
    "draft_project",
    "validation_errors",
    "project_id",
    "submission_result",
    "orchestrator",
]:
    if key not in st.session_state:
        st.session_state[key] = None

if st.session_state.step is None:
    st.session_state.step = 1

if st.session_state.orchestrator is None:
    st.session_state.orchestrator = ReviewOrchestrator()

orchestrator: ReviewOrchestrator = st.session_state.orchestrator


# ── step indicator ────────────────────────────────────────────────────────────
steps = ["1 · Upload & Parse", "2 · Enrich", "3 · Review & Edit", "4 · Submitted"]
cols = st.columns(4)
for i, (col, label) in enumerate(zip(cols, steps), start=1):
    with col:
        if i == st.session_state.step:
            st.markdown(f"**:blue[{label}]**")
        elif i < st.session_state.step:
            st.markdown(f"~~{label}~~ ✓")
        else:
            st.markdown(f"<span style='color:grey'>{label}</span>", unsafe_allow_html=True)

st.divider()


# ════════════════════════════════════════════════════════════════════════════
# STEP 1 — Upload & Parse
# ════════════════════════════════════════════════════════════════════════════
if st.session_state.step == 1:
    st.subheader("Step 1 — Upload & Parse Statement of Work")

    uploaded = st.file_uploader("Upload SoW PDF", type=["pdf"])

    if uploaded is None and SAMPLE_PDF.exists():
        st.info(f"No file uploaded — will use sample: `{SAMPLE_PDF.name}`")

    if st.button("Parse SoW", type="primary"):
        if uploaded:
            pdf_bytes = uploaded.read()
            pdf_source = pdf_bytes
        elif SAMPLE_PDF.exists():
            pdf_source = str(SAMPLE_PDF)
        else:
            st.error("No PDF available. Run `python generate_sample_data.py` first.")
            st.stop()

        with st.spinner("Agent 1 (SoWParser) extracting fields…"):
            try:
                from agents.sow_parser_agent import SoWParserAgent
                from tools.pdf_reader import extract_text_from_bytes, extract_text_from_pdf

                if isinstance(pdf_source, bytes):
                    pdf_text = extract_text_from_bytes(pdf_source)
                else:
                    pdf_text = extract_text_from_pdf(pdf_source)

                agent = SoWParserAgent()
                extracted = agent.parse(pdf_text)
                st.session_state.extracted_data = extracted
                st.success("SoW parsed successfully!")
            except Exception as e:
                st.error(f"Parse failed: {e}")
                st.stop()

    if st.session_state.extracted_data:
        extracted = st.session_state.extracted_data
        st.subheader("Extracted Fields")

        def show_field(label: str, value) -> None:
            col1, col2 = st.columns([1, 2])
            with col1:
                st.markdown(f"**{label}**")
            with col2:
                if value is None or value == [] or value == "":
                    st.markdown('<span style="color:red">Not found</span>', unsafe_allow_html=True)
                else:
                    if isinstance(value, list):
                        st.markdown(", ".join(str(v) for v in value))
                    else:
                        st.markdown(str(value))

        show_field("Client Name", extracted.client_name)
        show_field("Project Title", extracted.project_title)
        show_field("Start Date", extracted.start_date)
        show_field("End Date", extracted.end_date)
        show_field("Budget", f"£{extracted.budget:,.0f}" if extracted.budget else None)
        show_field("Currency", extracted.currency)
        show_field("Team Size", extracted.team_size)
        show_field("Payment Terms", extracted.payment_terms)
        show_field("Technologies", extracted.technologies)
        show_field("Deliverables", extracted.deliverables)
        show_field("Assumptions", extracted.assumptions)
        show_field("Out of Scope", extracted.out_of_scope)

        st.divider()
        if st.button("Next: Enrich Data →"):
            st.session_state.step = 2
            st.rerun()


# ════════════════════════════════════════════════════════════════════════════
# STEP 2 — Enrich with Master Data
# ════════════════════════════════════════════════════════════════════════════
elif st.session_state.step == 2:
    st.subheader("Step 2 — Enrich with Master Data")

    if st.button("Enrich Project Data", type="primary"):
        with st.spinner("Agent 2 (MasterDataEnricher) enriching…"):
            try:
                from agents.master_data_agent import MasterDataAgent

                agent = MasterDataAgent()
                enriched = agent.enrich(st.session_state.extracted_data)
                st.session_state.enriched_data = enriched
                st.success("Enrichment complete!")
            except Exception as e:
                st.error(f"Enrichment failed: {e}")
                st.stop()

    if st.session_state.enriched_data:
        enriched = st.session_state.enriched_data

        # Client match
        st.subheader("Client Match")
        tier_colour = {"Gold": "🟡", "Silver": "⚪", "Platinum": "💎"}.get(
            enriched.account_manager or "", ""
        )
        col1, col2, col3 = st.columns(3)
        col1.metric("Client ID", enriched.client_id or "Not found")
        col2.metric("Account Manager", enriched.account_manager or "—")
        col3.metric("Delivery Framework", enriched.delivery_framework or "—")

        # Team composition table
        if enriched.team_composition:
            st.subheader("Team Composition")
            rows = []
            total_cost = 0
            for member in enriched.team_composition:
                role = member.get("role", "")
                count = member.get("count", 1)
                rate = member.get("day_rate", 0)
                # Assume 130 working days in 6-month project
                days = 130
                cost = count * rate * days
                total_cost += cost
                rows.append(
                    {
                        "Role": role,
                        "Count": count,
                        "Day Rate (£)": f"£{rate:,}",
                        "Est. Total Cost (£)": f"£{cost:,.0f}",
                    }
                )
            st.table(rows)
            st.metric("Total Estimated Cost (130 days)", f"£{total_cost:,.0f}")

        if enriched.validation_errors:
            for err in enriched.validation_errors:
                st.warning(err)

        st.divider()
        if st.button("Next: Review Draft →"):
            # Pre-populate draft project
            from agents.project_draft_agent import ProjectDraftAgent, _validate_impl, _load_schema

            if st.session_state.draft_project is None:
                with st.spinner("Agent 3 creating draft…"):
                    try:
                        agent = ProjectDraftAgent()
                        project, errors, pid = agent.draft(enriched)
                        st.session_state.draft_project = project
                        st.session_state.validation_errors = errors
                        st.session_state.project_id = pid
                    except Exception as e:
                        st.error(f"Draft creation failed: {e}")
                        st.stop()

            st.session_state.step = 3
            st.rerun()


# ════════════════════════════════════════════════════════════════════════════
# STEP 3 — Review & Edit Draft
# ════════════════════════════════════════════════════════════════════════════
elif st.session_state.step == 3:
    st.subheader("Step 3 — Review & Edit Draft Project")

    project: AccelerateProject = st.session_state.draft_project
    errors: list[str] = st.session_state.validation_errors or []

    if project is None:
        st.error("No draft project found. Please go back and create one.")
        if st.button("← Back"):
            st.session_state.step = 2
            st.rerun()
        st.stop()

    st.info(f"Draft ID: **{st.session_state.project_id}**")

    col1, col2 = st.columns(2)

    with col1:
        project_title = st.text_input("Project Title", value=project.project_title or "")
        client_id = st.text_input("Client ID", value=project.client_id or "")

        pt_index = 0
        if project.project_type and project.project_type in PROJECT_TYPES:
            pt_index = PROJECT_TYPES.index(project.project_type)
        project_type = st.selectbox("Project Type", PROJECT_TYPES, index=pt_index)

        start_date = st.text_input("Start Date", value=project.start_date or "")
        end_date = st.text_input("End Date", value=project.end_date or "")
        budget = st.number_input(
            "Budget", value=float(project.budget or 0), min_value=0.0, step=1000.0
        )

    with col2:
        curr_index = 0
        currencies = ["GBP", "EUR", "USD"]
        if project.currency and project.currency in currencies:
            curr_index = currencies.index(project.currency)
        currency = st.selectbox("Currency", currencies, index=curr_index)

        fw_index = 0
        if project.delivery_framework and project.delivery_framework in FRAMEWORKS:
            fw_index = FRAMEWORKS.index(project.delivery_framework)
        delivery_framework = st.selectbox("Delivery Framework", FRAMEWORKS, index=fw_index)

        project_manager = st.text_input("Project Manager", value=project.project_manager or "")

        loc_index = 0
        if project.location and project.location in LOCATIONS:
            loc_index = LOCATIONS.index(project.location)
        location = st.selectbox("Location", LOCATIONS, index=loc_index)

    # Validation error display
    if errors:
        st.subheader("Validation Issues")
        for err in errors:
            st.warning(err)

    # Re-validate on current form values
    current_vals = {
        "project_title": project_title,
        "client_id": client_id,
        "project_type": project_type,
        "start_date": start_date,
        "end_date": end_date,
        "budget": budget,
        "currency": currency,
        "delivery_framework": delivery_framework,
        "project_manager": project_manager,
        "location": location,
        "team_composition": project.team_composition,
    }
    live_errors = []
    required_fields = [
        "project_title", "client_id", "project_type", "start_date",
        "end_date", "budget", "currency", "delivery_framework",
        "project_manager", "location", "team_composition",
    ]
    for field in required_fields:
        val = current_vals.get(field)
        if not val or val == 0.0 or val == []:
            live_errors.append(f"'{field}' is required and cannot be empty.")

    has_errors = bool(live_errors)

    st.divider()
    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        if st.button("← Back to Enrichment"):
            st.session_state.step = 2
            st.rerun()
    with col_btn2:
        submit_clicked = st.button(
            "Approve & Submit ✓",
            type="primary",
            disabled=has_errors,
        )

    if has_errors:
        st.error("Fix validation errors above before submitting.")
        for e in live_errors:
            st.caption(f"• {e}")

    if submit_clicked and not has_errors:
        # Apply any edits
        edits = {
            "project_title": project_title,
            "client_id": client_id,
            "project_type": project_type,
            "start_date": start_date,
            "end_date": end_date,
            "budget": budget,
            "currency": currency,
            "delivery_framework": delivery_framework,
            "project_manager": project_manager,
            "location": location,
        }
        updated_project = orchestrator.apply_edits(project, edits)
        st.session_state.draft_project = updated_project

        with st.spinner("Submitting to Accelerate…"):
            try:
                result = orchestrator.submit(st.session_state.project_id, updated_project)
                st.session_state.submission_result = result
                st.session_state.step = 4
                st.rerun()
            except Exception as e:
                st.error(f"Submission failed: {e}")


# ════════════════════════════════════════════════════════════════════════════
# STEP 4 — Submission Confirmation
# ════════════════════════════════════════════════════════════════════════════
elif st.session_state.step == 4:
    st.subheader("Step 4 — Submission Confirmation")

    result = st.session_state.submission_result
    project: AccelerateProject = st.session_state.draft_project

    if result is None:
        st.error("No submission result found.")
        st.stop()

    # Success banner
    st.markdown(
        f"""
        <div style="background:#d4edda;padding:20px;border-radius:8px;text-align:center">
            <h1 style="color:#155724">{result.project_id}</h1>
            <span style="background:#28a745;color:white;padding:6px 16px;border-radius:20px;font-size:16px">
                ✓ Submitted
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(f"**Accelerate URL:** [{result.accelerate_url}]({result.accelerate_url})")
    st.caption(f"Submitted at: {result.created_at}")

    # Summary table
    st.subheader("Submitted Project Summary")
    if project:
        summary_rows = [
            {"Field": "Project Title", "Value": project.project_title},
            {"Field": "Client ID", "Value": project.client_id},
            {"Field": "Project Type", "Value": project.project_type},
            {"Field": "Start Date", "Value": project.start_date},
            {"Field": "End Date", "Value": project.end_date},
            {"Field": "Budget", "Value": f"£{project.budget:,.0f}" if project.budget else "—"},
            {"Field": "Currency", "Value": project.currency},
            {"Field": "Delivery Framework", "Value": project.delivery_framework},
            {"Field": "Project Manager", "Value": project.project_manager},
            {"Field": "Location", "Value": project.location},
            {"Field": "Status", "Value": result.status},
        ]
        st.table(summary_rows)

    # Download summary
    if st.button("📥 Download Summary"):
        OUTPUT_DIR.mkdir(exist_ok=True)
        summary_path = OUTPUT_DIR / "submission_summary.txt"
        lines = [
            "PROJECT CREATION AGENT — SUBMISSION SUMMARY",
            "=" * 50,
            f"Project ID:         {result.project_id}",
            f"Status:             {result.status}",
            f"Submitted At:       {result.created_at}",
            f"Accelerate URL:     {result.accelerate_url}",
            "",
            "PROJECT DETAILS",
            "-" * 50,
        ]
        if project:
            for row in summary_rows:
                lines.append(f"{row['Field']:<25} {row['Value']}")
        content = "\n".join(lines)
        summary_path.write_text(content, encoding="utf-8")
        st.download_button(
            label="Save submission_summary.txt",
            data=content,
            file_name="submission_summary.txt",
            mime="text/plain",
        )
        st.success(f"Also saved to: {summary_path}")

    st.divider()
    if st.button("🔄 Start New Project"):
        for key in [
            "step", "extracted_data", "enriched_data", "draft_project",
            "validation_errors", "project_id", "submission_result",
        ]:
            st.session_state[key] = None
        st.session_state.step = 1
        st.rerun()
