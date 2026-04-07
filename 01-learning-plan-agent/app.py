"""
app.py — Streamlit UI for the Learning Plan Agent.

Run with:
    streamlit run app.py
  or double-click run.bat
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from dotenv import load_dotenv
load_dotenv(_ROOT.parent / ".env")
load_dotenv(_ROOT / ".env")

import streamlit as st
from tools.lms_tools import load_courses

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Learning Plan Agent",
    page_icon="📚",
    layout="wide",
)

ALL_COURSES = load_courses()
COURSE_MAP  = {c["id"]: c for c in ALL_COURSES}
LEVELS      = ["beginner", "intermediate", "advanced"]
GRADES      = ["A", "B", "C", "D"]

def _load_sample() -> dict:
    with open(_ROOT / "data" / "sample_learner_profile.json", encoding="utf-8") as f:
        return json.load(f)

def _course_card(course: dict) -> None:
    icon = {"beginner": "🟢", "intermediate": "🟡", "advanced": "🔴"}.get(course["level"], "⚪")
    st.markdown(f"**{icon} {course['title']}**  \n"
                f"_{course['category']} · {course['level']} · {course['duration_hours']}h_  \n"
                f"{course['description']}")
    st.divider()

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title("📚 Learning Plan Agent")
st.caption("Fill in your profile below, click **Generate Plan**, and get a personalised week-by-week study plan.")
st.divider()

# ---------------------------------------------------------------------------
# Profile form  (main area, not sidebar)
# ---------------------------------------------------------------------------
sample = _load_sample()

with st.form("profile_form"):
    st.subheader("Your Profile")

    col1, col2 = st.columns(2)
    with col1:
        name = st.text_input("Your name", value=sample["name"])
        grade = st.selectbox(
            "Current grade",
            GRADES,
            index=GRADES.index(sample["current_grade"]),
            help="A = excellent, B = good, C = average, D = struggling",
        )
    with col2:
        skill_level = st.selectbox(
            "Skill level",
            LEVELS,
            index=LEVELS.index(sample["skill_level"]),
        )
        completed = st.multiselect(
            "Courses already completed",
            options=[c["id"] for c in ALL_COURSES],
            default=sample["completed_courses"],
            format_func=lambda cid: f"{cid} — {COURSE_MAP[cid]['title']}",
        )

    learning_goal = st.text_area(
        "Learning goal",
        value=sample["learning_goal"],
        height=80,
        help="Describe what you want to achieve. Be specific!",
    )

    submitted = st.form_submit_button("🚀 Generate Learning Plan", use_container_width=True, type="primary")

# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------
if not submitted:
    st.divider()
    st.subheader("Available Courses")
    for course in ALL_COURSES:
        _course_card(course)

else:
    profile = {
        "name": name,
        "current_grade": grade,
        "skill_level": skill_level,
        "learning_goal": learning_goal,
        "completed_courses": completed,
    }

    prog = st.progress(0, text="Starting...")

    with st.spinner("Step 1/3 — CourseAgent: finding relevant courses..."):
        try:
            from agents import run_course_fetcher_agent
            recommended_ids = run_course_fetcher_agent(profile)
            prog.progress(33, text="Step 1/3 done — courses found")
        except Exception as exc:
            st.error(f"CourseAgent failed: {exc}")
            st.stop()

    with st.spinner("Step 2/3 — PrereqResolverAgent: resolving prerequisite chain..."):
        try:
            from agents import run_prereq_resolver_agent
            prereq_result = run_prereq_resolver_agent(
                target_course_ids=recommended_ids,
                completed_course_ids=completed,
            )
            prog.progress(66, text="Step 2/3 done — prerequisites resolved")
        except Exception as exc:
            st.error(f"PrereqResolverAgent failed: {exc}")
            st.stop()

    ordered_ids = prereq_result.get("ordered_course_ids", [])
    explanation = prereq_result.get("explanation", "")

    with st.spinner("Step 3/3 — PlanGeneratorAgent: writing your learning plan..."):
        try:
            from agents import run_plan_generator_agent
            plan_markdown = run_plan_generator_agent(
                ordered_course_ids=ordered_ids,
                learner_profile=profile,
                prereq_explanation=explanation,
            )
            prog.progress(100, text="Done!")
        except Exception as exc:
            st.error(f"PlanGeneratorAgent failed: {exc}")
            st.stop()

    from main import save_plan
    md_path, pdf_path = save_plan(plan_markdown, name)

    st.success(f"Plan ready for **{name}**! Saved to `output/`.")

    # ------------------------------------------------------------------
    # Results
    # ------------------------------------------------------------------
    tab1, tab2, tab3 = st.tabs(["📋 Learning Plan", "🔗 Prerequisite Chain", "📦 Courses"])

    with tab1:
        st.markdown(plan_markdown)
        c1, c2 = st.columns(2)
        with c1:
            st.download_button(
                "⬇️ Download Markdown",
                data=plan_markdown,
                file_name="learning_plan.md",
                mime="text/markdown",
                use_container_width=True,
            )
        with c2:
            with open(pdf_path, "rb") as f:
                st.download_button(
                    "⬇️ Download PDF",
                    data=f.read(),
                    file_name="learning_plan.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )

    with tab2:
        st.subheader(f"Study order — {len(ordered_ids)} courses")
        if explanation:
            st.info(explanation)
        for i, cid in enumerate(ordered_ids, 1):
            c = COURSE_MAP.get(cid, {})
            icon = {"beginner": "🟢", "intermediate": "🟡", "advanced": "🔴"}.get(c.get("level",""), "⚪")
            st.markdown(f"**{i}.** {icon} `{cid}` — {c.get('title', cid)} *({c.get('duration_hours','?')}h)*")

    with tab3:
        st.subheader("Course details")
        for cid in ordered_ids:
            course = COURSE_MAP.get(cid)
            if course:
                _course_card(course)
