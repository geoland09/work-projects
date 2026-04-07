"""
app.py — Streamlit 4-step wizard for the Recruitment Agents pipeline.

Steps:
  1. Match Candidates     — upload JD + resumes, run Agent 1
  2. Interview Questions  — generate questions for selected candidate, run Agent 2
  3. Evaluation Results   — submit answers, run Agent 3
  4. Learning Plan        — generate skill-gap plan, run Agent 4

Run with:
    streamlit run app.py
"""

import os
import sys
import json
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# ─── Path setup ───────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

# ─── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Recruitment Agents",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
.step-header { font-size: 1.4rem; font-weight: 700; margin-bottom: 0.5rem; }
.score-green  { color: #28a745; font-weight: bold; }
.score-yellow { color: #ffc107; font-weight: bold; }
.score-red    { color: #dc3545; font-weight: bold; }
.skill-badge {
    display: inline-block;
    background: #e9ecef;
    border-radius: 12px;
    padding: 2px 10px;
    margin: 2px;
    font-size: 0.82rem;
    color: #495057;
}
.missing-badge {
    display: inline-block;
    background: #fff3cd;
    border-radius: 12px;
    padding: 2px 10px;
    margin: 2px;
    font-size: 0.82rem;
    color: #856404;
}
</style>
""", unsafe_allow_html=True)


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _load_default_text(filename: str) -> str:
    path = DATA_DIR / filename
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


def _score_color(score: int) -> str:
    if score >= 70:
        return "score-green"
    if score >= 40:
        return "score-yellow"
    return "score-red"


def _score_color_hex(score: int) -> str:
    if score >= 70:
        return "#28a745"
    if score >= 40:
        return "#ffc107"
    return "#dc3545"


def _badge_html(skills: list[str], css_class: str = "skill-badge") -> str:
    return "".join(f'<span class="{css_class}">{s}</span>' for s in skills)


def _check_api_key() -> bool:
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key or key == "your-api-key-here":
        st.error(
            "ANTHROPIC_API_KEY is not set. "
            "Copy `.env.example` to `.env` and add your API key, then restart."
        )
        return False
    return True


# ─── Session state initialisation ─────────────────────────────────────────────

def _init_state() -> None:
    defaults = {
        "step": 1,
        "matched_candidates": None,
        "selected_candidate": None,
        "questions": None,
        "answers": {},
        "evaluations": None,
        "overall_interview_score": None,
        "learning_plan": None,
        "jd_text": None,
        "resumes": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


_init_state()


# ─── Sidebar navigation ───────────────────────────────────────────────────────

with st.sidebar:
    st.title("🤖 Recruitment Agents")
    st.caption("Powered by AutoGen + Claude")
    st.divider()

    steps = {
        1: "📋 Step 1 — Match Candidates",
        2: "❓ Step 2 — Interview Questions",
        3: "📊 Step 3 — Evaluation Results",
        4: "📚 Step 4 — Learning Plan",
    }

    for step_num, label in steps.items():
        if step_num == st.session_state.step:
            st.markdown(f"**→ {label}**")
        elif step_num < st.session_state.step:
            st.markdown(f"✅ {label}")
        else:
            st.markdown(f"⬜ {label}")

    st.divider()
    if st.button("🔄 Start Over", use_container_width=True):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        _init_state()
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# STEP 1 — Match Candidates
# ══════════════════════════════════════════════════════════════════════════════

if st.session_state.step == 1:
    st.markdown('<p class="step-header">📋 Step 1: Candidate Matching</p>', unsafe_allow_html=True)
    st.write("Upload a job description and up to 3 resumes to find the best matches.")

    col1, col2 = st.columns([1, 1])

    with col1:
        st.subheader("Job Description")
        jd_file = st.file_uploader(
            "Upload JD (.txt)",
            type=["txt"],
            key="jd_upload",
            help="Leave empty to use the default Senior Python Developer JD",
        )
        if jd_file:
            jd_text = jd_file.read().decode("utf-8")
            st.success(f"Loaded: {jd_file.name}")
        else:
            jd_text = _load_default_text("job_description.txt")
            st.info("Using default: Senior Python Developer JD")

        with st.expander("Preview JD"):
            st.text(jd_text[:800] + "..." if len(jd_text) > 800 else jd_text)

    with col2:
        st.subheader("Candidate Resumes")
        resumes = []
        default_names = ["Alexandra Ionescu", "Mihai Popescu", "Andrei Stan"]
        default_files = ["resume_1.txt", "resume_2.txt", "resume_3.txt"]

        uploaded_resumes = st.file_uploader(
            "Upload up to 3 resumes (.txt)",
            type=["txt"],
            accept_multiple_files=True,
            key="resume_upload",
            help="Leave empty to use the 3 sample resumes",
        )

        if uploaded_resumes:
            for i, f in enumerate(uploaded_resumes[:3]):
                text = f.read().decode("utf-8")
                name = f.name.replace(".txt", "").replace("_", " ").title()
                resumes.append({"name": name, "text": text})
            st.success(f"Loaded {len(resumes)} resume(s)")
        else:
            for i, (name, fname) in enumerate(zip(default_names, default_files)):
                text = _load_default_text(fname)
                if text:
                    resumes.append({"name": name, "text": text})
            st.info(f"Using {len(resumes)} default sample resumes")

    st.divider()

    if st.button("🔍 Match Candidates", type="primary", use_container_width=True):
        if not _check_api_key():
            st.stop()
        if not jd_text:
            st.error("Job description is empty.")
            st.stop()
        if not resumes:
            st.error("No resumes loaded.")
            st.stop()

        st.session_state.jd_text = jd_text
        st.session_state.resumes = resumes

        try:
            from agents.jd_cv_matcher_agent import run_jd_cv_matcher

            with st.spinner("Agent 1 is matching candidates... this may take a moment."):
                matched = run_jd_cv_matcher(jd_text=jd_text, resumes=resumes)

            st.session_state.matched_candidates = matched
        except Exception as exc:
            st.error(f"Agent error: {exc}")
            st.stop()

    # ── Show results ──────────────────────────────────────────────────────────
    if st.session_state.matched_candidates:
        matched = st.session_state.matched_candidates
        st.subheader("Matching Results")

        # Table
        table_data = []
        for c in matched:
            score = c["overall_score"]
            color_class = _score_color(score)
            table_data.append({
                "Candidate": c["name"],
                "Score": score,
                "Experience (yrs)": c["experience_years"],
                "Matched Skills": len(c["matched_skills"]),
                "Missing Skills": len(c["missing_skills"]),
                "Verdict": c["recommendation"],
            })

        st.dataframe(
            table_data,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Score": st.column_config.ProgressColumn(
                    "Score /100",
                    min_value=0,
                    max_value=100,
                    format="%d",
                )
            },
        )

        st.subheader("Candidate Details")
        for c in matched:
            score = c["overall_score"]
            color = _score_color_hex(score)
            with st.expander(f"{c['name']} — Score: {score}/100", expanded=(score == max(x['overall_score'] for x in matched))):
                col_a, col_b, col_c = st.columns(3)
                with col_a:
                    st.metric("Match Score", f"{score}/100")
                with col_b:
                    st.metric("Experience", f"{c['experience_years']} years")
                with col_c:
                    st.metric("Verdict", c["recommendation"])

                st.markdown("**Matched Skills:**")
                st.markdown(
                    _badge_html(c["matched_skills"], "skill-badge"),
                    unsafe_allow_html=True,
                )

                if c["missing_skills"]:
                    st.markdown("**Missing Skills:**")
                    st.markdown(
                        _badge_html(c["missing_skills"], "missing-badge"),
                        unsafe_allow_html=True,
                    )

        st.divider()
        st.subheader("Select Candidate for Interview")

        candidate_options = {c["name"]: c for c in matched}
        selected_name = st.radio(
            "Choose a candidate to proceed with:",
            options=list(candidate_options.keys()),
            index=0,
            horizontal=True,
        )

        if st.button("➡️ Proceed to Interview Questions", type="primary"):
            st.session_state.selected_candidate = candidate_options[selected_name]
            st.session_state.step = 2
            st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# STEP 2 — Generate Interview Questions
# ══════════════════════════════════════════════════════════════════════════════

elif st.session_state.step == 2:
    candidate = st.session_state.selected_candidate
    jd_text = st.session_state.jd_text or _load_default_text("job_description.txt")

    st.markdown('<p class="step-header">❓ Step 2: Interview Questions</p>', unsafe_allow_html=True)
    st.write(f"Generating 10 technical questions tailored for **{candidate['name']}**.")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Candidate", candidate["name"])
    with col2:
        st.metric("Match Score", f"{candidate['overall_score']}/100")
    with col3:
        st.metric("Skill Gaps", len(candidate["missing_skills"]))

    if candidate["missing_skills"]:
        st.markdown("**Skill gaps being targeted:**")
        st.markdown(
            _badge_html(candidate["missing_skills"], "missing-badge"),
            unsafe_allow_html=True,
        )

    st.divider()

    if st.button("⚡ Generate Interview Questions", type="primary", use_container_width=True):
        if not _check_api_key():
            st.stop()
        try:
            from agents.question_generator_agent import run_question_generator

            with st.spinner("Agent 2 is generating 10 interview questions..."):
                questions = run_question_generator(
                    jd_text=jd_text,
                    missing_skills=candidate["missing_skills"],
                    candidate_name=candidate["name"],
                )

            st.session_state.questions = questions
            st.session_state.answers = {q["question_id"]: "" for q in questions}
        except Exception as exc:
            st.error(f"Agent error: {exc}")
            st.stop()

    # ── Show questions ────────────────────────────────────────────────────────
    if st.session_state.questions:
        questions = st.session_state.questions

        st.subheader(f"Interview Questions ({len(questions)} total)")

        by_diff: dict[str, list] = {"easy": [], "medium": [], "hard": []}
        for q in questions:
            by_diff.setdefault(q["difficulty"], []).append(q)

        diff_colors = {"easy": "🟢", "medium": "🟡", "hard": "🔴"}
        tab_easy, tab_medium, tab_hard = st.tabs(
            [f"🟢 Easy ({len(by_diff['easy'])})",
             f"🟡 Medium ({len(by_diff['medium'])})",
             f"🔴 Hard ({len(by_diff['hard'])})"]
        )

        def render_questions_tab(tab, difficulty: str) -> None:
            with tab:
                for q in by_diff.get(difficulty, []):
                    with st.container():
                        st.markdown(f"**{q['question_id']}** · `{q['skill_tested']}`")
                        st.write(q["question_text"])

                        answer_key = f"answer_{q['question_id']}"
                        answer = st.text_area(
                            f"Your answer ({q['question_id']})",
                            value=st.session_state.answers.get(q["question_id"], ""),
                            height=120,
                            key=answer_key,
                            placeholder="Type your answer here...",
                        )
                        st.session_state.answers[q["question_id"]] = answer
                        st.divider()

        render_questions_tab(tab_easy, "easy")
        render_questions_tab(tab_medium, "medium")
        render_questions_tab(tab_hard, "hard")

        # Submit button — disabled until all answers filled
        all_answered = all(
            st.session_state.answers.get(q["question_id"], "").strip()
            for q in questions
        )
        answered_count = sum(
            1 for q in questions
            if st.session_state.answers.get(q["question_id"], "").strip()
        )

        st.info(f"Answered: {answered_count} / {len(questions)} questions")

        col_back, col_submit = st.columns([1, 3])
        with col_back:
            if st.button("← Back"):
                st.session_state.step = 1
                st.rerun()
        with col_submit:
            submit_disabled = not all_answered
            if st.button(
                "📤 Submit Answers" + ("" if all_answered else " (fill all answers first)"),
                type="primary",
                disabled=submit_disabled,
                use_container_width=True,
            ):
                st.session_state.step = 3
                st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# STEP 3 — Evaluation Results
# ══════════════════════════════════════════════════════════════════════════════

elif st.session_state.step == 3:
    candidate = st.session_state.selected_candidate
    questions = st.session_state.questions
    answers = st.session_state.answers

    st.markdown('<p class="step-header">📊 Step 3: Evaluation Results</p>', unsafe_allow_html=True)
    st.write(f"Evaluating {len(questions)} answers from **{candidate['name']}**.")

    if st.button("🎯 Evaluate Answers", type="primary", use_container_width=True):
        if not _check_api_key():
            st.stop()
        try:
            from agents.answer_evaluator_agent import run_answer_evaluator

            with st.spinner("Agent 3 is evaluating all answers..."):
                evaluations, overall_score = run_answer_evaluator(
                    questions=questions,
                    answers=answers,
                )

            st.session_state.evaluations = evaluations
            st.session_state.overall_interview_score = overall_score
        except Exception as exc:
            st.error(f"Agent error: {exc}")
            st.stop()

    # ── Show evaluation results ───────────────────────────────────────────────
    if st.session_state.evaluations:
        evaluations = st.session_state.evaluations
        overall_score = st.session_state.overall_interview_score

        # Overall score metric
        st.divider()
        col1, col2, col3 = st.columns([1, 1, 1])
        with col1:
            st.metric("Candidate Match Score", f"{candidate['overall_score']}/100")
        with col2:
            color = _score_color_hex(overall_score)
            st.markdown(
                f"<h2 style='text-align:center; color:{color}'>Interview Score<br>"
                f"<span style='font-size:2.5rem'>{overall_score}/100</span></h2>",
                unsafe_allow_html=True,
            )
        with col3:
            if overall_score >= 70:
                verdict = "Pass ✅"
            elif overall_score >= 40:
                verdict = "Borderline ⚠️"
            else:
                verdict = "Did Not Pass ❌"
            st.metric("Interview Verdict", verdict)

        st.divider()
        st.subheader("Per-Question Breakdown")

        for ev in evaluations:
            score = ev["score"]
            color = _score_color_hex(score * 10)
            with st.expander(
                f"{ev['question_id']} — Score: {score}/10 | {ev['question_text'][:60]}...",
                expanded=False,
            ):
                st.markdown(f"**Question:** {ev['question_text']}")
                st.markdown(f"**Candidate Answer:** {ev['candidate_answer']}")
                st.divider()

                col_score, col_feedback = st.columns([1, 3])
                with col_score:
                    st.metric("Score", f"{score}/10")
                    st.progress(score / 10)
                with col_feedback:
                    st.markdown(f"**Feedback:** {ev['feedback']}")
                    if ev["improvements"]:
                        st.markdown("**Areas to improve:**")
                        for imp in ev["improvements"]:
                            st.markdown(f"- {imp}")

        st.divider()
        col_back, col_plan = st.columns([1, 3])
        with col_back:
            if st.button("← Back"):
                st.session_state.step = 2
                st.rerun()
        with col_plan:
            if st.button("📚 Generate Learning Plan", type="primary", use_container_width=True):
                st.session_state.step = 4
                st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# STEP 4 — Learning Plan
# ══════════════════════════════════════════════════════════════════════════════

elif st.session_state.step == 4:
    candidate = st.session_state.selected_candidate

    st.markdown('<p class="step-header">📚 Step 4: Personalised Learning Plan</p>', unsafe_allow_html=True)
    st.write(
        f"Creating a skill-gap learning plan for **{candidate['name']}** "
        f"addressing: {', '.join(candidate['missing_skills']) or 'general skills'}."
    )

    if st.button("🚀 Generate Learning Plan", type="primary", use_container_width=True):
        if not _check_api_key():
            st.stop()
        try:
            from agents.skill_gap_planner_agent import run_skill_gap_planner

            with st.spinner("Agent 4 is building your personalised learning plan..."):
                plan = run_skill_gap_planner(
                    candidate_name=candidate["name"],
                    skill_gaps=candidate["missing_skills"],
                )

            st.session_state.learning_plan = plan
        except Exception as exc:
            st.error(f"Agent error: {exc}")
            st.stop()

    # ── Show learning plan ────────────────────────────────────────────────────
    if st.session_state.learning_plan:
        plan = st.session_state.learning_plan

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Candidate", plan["candidate_name"])
        with col2:
            st.metric("Duration", f"{plan['timeline_weeks']} weeks")
        with col3:
            st.metric("Resources", len(plan["resources"]))

        st.divider()

        # Skill gap badges
        st.subheader("Skill Gaps to Address")
        st.markdown(
            _badge_html(plan["skill_gaps"], "missing-badge"),
            unsafe_allow_html=True,
        )

        st.divider()

        # Resources grouped by skill
        st.subheader("Learning Resources")
        resources_by_skill: dict[str, list] = {}
        for r in plan["resources"]:
            skill = r.get("skill", "Other")
            resources_by_skill.setdefault(skill, []).append(r)

        for skill, res_list in resources_by_skill.items():
            with st.expander(f"📖 {skill} ({len(res_list)} resource{'s' if len(res_list)>1 else ''})", expanded=False):
                for r in res_list:
                    level_emoji = {"beginner": "🟢", "intermediate": "🟡", "advanced": "🔴"}.get(r.get("level",""), "⚪")
                    type_emoji = {"course": "🎓", "book": "📚", "tutorial": "💻"}.get(r.get("type",""), "📄")
                    st.markdown(
                        f"{type_emoji} **{r['resource_name']}** "
                        f"{level_emoji} `{r.get('level','')}` · "
                        f"⏱ {r.get('duration_hours', '?')}h · "
                        f"[Link]({r.get('url','#')})"
                    )

        st.divider()

        # Week-by-week timeline table
        st.subheader("Week-by-Week Schedule")
        if plan["weekly_plan"]:
            week_data = [
                {"Week": i + 1, "Activity": week}
                for i, week in enumerate(plan["weekly_plan"])
            ]
            st.dataframe(week_data, use_container_width=True, hide_index=True)

        st.divider()

        # Download report
        st.subheader("Download Full Report")

        def _generate_report() -> str:
            matched = st.session_state.matched_candidates or []
            questions = st.session_state.questions or []
            evaluations = st.session_state.evaluations or []
            overall_score = st.session_state.overall_interview_score or 0

            lines = [
                "RECRUITMENT AGENTS — FULL PIPELINE REPORT",
                "=" * 60,
                "",
                "CANDIDATE RANKINGS",
                "-" * 40,
            ]
            for i, c in enumerate(matched, 1):
                lines += [
                    f"{i}. {c['name']} — Score: {c['overall_score']}/100 ({c['recommendation']})",
                    f"   Experience: {c['experience_years']} years",
                    f"   Matched: {', '.join(c['matched_skills'])}",
                    f"   Missing: {', '.join(c['missing_skills'])}",
                    "",
                ]

            lines += [
                "",
                f"SELECTED CANDIDATE: {candidate['name']}",
                "=" * 60,
                "",
                "INTERVIEW QUESTIONS & EVALUATIONS",
                "-" * 40,
            ]
            for q in questions:
                qid = q["question_id"]
                ev = next((e for e in evaluations if e["question_id"] == qid), None)
                score_str = f"Score: {ev['score']}/10" if ev else "Not evaluated"
                lines += [
                    f"{qid} [{q['difficulty'].upper()}] [{q['skill_tested']}]",
                    f"Q: {q['question_text']}",
                    f"A: {st.session_state.answers.get(qid, '[no answer]')}",
                    f"→ {score_str}",
                ]
                if ev:
                    lines.append(f"   Feedback: {ev['feedback']}")
                lines.append("")

            lines += [
                f"OVERALL INTERVIEW SCORE: {overall_score}/100",
                "",
                "",
                f"LEARNING PLAN — {plan['candidate_name']}",
                "=" * 60,
                f"Duration: {plan['timeline_weeks']} weeks",
                f"Skill gaps: {', '.join(plan['skill_gaps'])}",
                "",
                "Resources:",
            ]
            for r in plan["resources"]:
                lines.append(f"  [{r.get('skill','')}] {r.get('resource_name','')} — {r.get('type','')} — {r.get('duration_hours','?')}h — {r.get('level','')}")

            lines += ["", "Week-by-week plan:"]
            for week in plan["weekly_plan"]:
                lines.append(f"  {week}")

            return "\n".join(lines)

        report_text = _generate_report()

        # Save to file
        report_path = OUTPUT_DIR / "report.txt"
        try:
            report_path.write_text(report_text, encoding="utf-8")
        except Exception:
            pass

        col_back, col_dl = st.columns([1, 3])
        with col_back:
            if st.button("← Back"):
                st.session_state.step = 3
                st.rerun()
        with col_dl:
            st.download_button(
                label="⬇️ Download Report (report.txt)",
                data=report_text,
                file_name="recruitment_report.txt",
                mime="text/plain",
                use_container_width=True,
                type="primary",
            )

        st.success(f"Report also saved to: {report_path}")

        if st.button("🔄 Start a New Evaluation", use_container_width=True):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            _init_state()
            st.rerun()
