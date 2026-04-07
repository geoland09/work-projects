"""
main.py — CLI entry point for the Recruitment Agents pipeline.

Runs all 4 agents end-to-end using the default sample data:
  1. JD_CV_Matcher    — matches 3 resumes against the job description
  2. QuestionGenerator — generates 10 interview questions for the top candidate
  3. AnswerEvaluator  — evaluates sample answers for each question
  4. SkillGapPlanner  — creates a learning plan for the top candidate

Usage:
    python main.py
    python main.py --candidate 2   # test with resume_2
"""

import os
import sys
import json
import argparse
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Validate env before importing agents
if not os.environ.get("ANTHROPIC_API_KEY"):
    print("ERROR: ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key.")
    sys.exit(1)

from agents.jd_cv_matcher_agent import run_jd_cv_matcher
from agents.question_generator_agent import run_question_generator
from agents.answer_evaluator_agent import run_answer_evaluator
from agents.skill_gap_planner_agent import run_skill_gap_planner


DATA_DIR = Path(__file__).parent / "data"
OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def load_text(path: Path) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def print_section(title: str) -> None:
    width = 60
    print(f"\n{'━' * width}")
    print(f"  {title}")
    print(f"{'━' * width}")


def main(target_candidate_index: int = 0) -> None:
    """Run the full recruitment pipeline end-to-end."""

    # ── Load default data ─────────────────────────────────────────────────────
    jd_text = load_text(DATA_DIR / "job_description.txt")
    resumes = [
        {"name": "Alexandra Ionescu", "text": load_text(DATA_DIR / "resume_1.txt")},
        {"name": "Mihai Popescu",     "text": load_text(DATA_DIR / "resume_2.txt")},
        {"name": "Andrei Stan",       "text": load_text(DATA_DIR / "resume_3.txt")},
    ]

    # ═══════════════════════════════════════════════════════════════════════════
    # STEP 1 — Match Candidates
    # ═══════════════════════════════════════════════════════════════════════════
    print_section("STEP 1: Matching Candidates Against Job Description")

    matched_candidates = run_jd_cv_matcher(jd_text=jd_text, resumes=resumes)

    print(f"\nResults (ranked by score):\n")
    for i, c in enumerate(matched_candidates, 1):
        print(f"  {i}. {c['name']}")
        print(f"     Score       : {c['overall_score']}/100")
        print(f"     Matched     : {', '.join(c['matched_skills'])}")
        print(f"     Missing     : {', '.join(c['missing_skills'])}")
        print(f"     Experience  : {c['experience_years']} years")
        print(f"     Verdict     : {c['recommendation']}")
        print()

    # Select candidate for interview
    idx = min(target_candidate_index, len(matched_candidates) - 1)
    selected = matched_candidates[idx]
    print(f"  → Selected for interview: {selected['name']} (score: {selected['overall_score']})")

    # ═══════════════════════════════════════════════════════════════════════════
    # STEP 2 — Generate Interview Questions
    # ═══════════════════════════════════════════════════════════════════════════
    print_section("STEP 2: Generating Interview Questions")

    questions = run_question_generator(
        jd_text=jd_text,
        missing_skills=selected["missing_skills"],
        candidate_name=selected["name"],
    )

    by_difficulty: dict[str, list] = {"easy": [], "medium": [], "hard": []}
    for q in questions:
        by_difficulty.setdefault(q["difficulty"], []).append(q)

    for diff in ["easy", "medium", "hard"]:
        print(f"\n  [{diff.upper()}]")
        for q in by_difficulty.get(diff, []):
            print(f"  {q['question_id']}. [{q['skill_tested']}] {q['question_text'][:90]}...")

    print(f"\n  Total questions generated: {len(questions)}")

    # ═══════════════════════════════════════════════════════════════════════════
    # STEP 3 — Simulate Candidate Answers & Evaluate
    # ═══════════════════════════════════════════════════════════════════════════
    print_section("STEP 3: Evaluating Candidate Answers")

    # Sample answers — simulate a mid-level candidate
    sample_answers: dict[str, str] = {}
    for q in questions:
        diff = q["difficulty"]
        if diff == "easy":
            sample_answers[q["question_id"]] = (
                f"I understand {q['skill_tested']} well. "
                "In my experience, the key concept here involves understanding the "
                "fundamentals and applying them correctly. For example, I've used this "
                "in production systems and it worked reliably."
            )
        elif diff == "medium":
            sample_answers[q["question_id"]] = (
                f"Regarding {q['skill_tested']}, I have practical experience with this. "
                "The main thing to consider is the trade-off between performance and "
                "maintainability. I've implemented this pattern in several projects "
                "using Python and it scales well. The key is to ensure proper "
                "configuration and testing."
            )
        else:  # hard
            sample_answers[q["question_id"]] = (
                f"This is a complex topic in {q['skill_tested']}. "
                "I would approach it by first analysing the bottleneck, then "
                "considering the system constraints. In my experience with distributed "
                "systems, the solution often involves caching, async processing, and "
                "horizontal scaling. I've dealt with similar challenges at scale."
            )

    evaluations, overall_score = run_answer_evaluator(
        questions=questions,
        answers=sample_answers,
    )

    for ev in evaluations:
        print(f"\n  {ev['question_id']} — Score: {ev['score']}/10")
        print(f"  Feedback: {ev['feedback'][:100]}...")

    print(f"\n  ► Overall Interview Score: {overall_score}/100")

    # ═══════════════════════════════════════════════════════════════════════════
    # STEP 4 — Generate Learning Plan
    # ═══════════════════════════════════════════════════════════════════════════
    print_section("STEP 4: Generating Personalised Learning Plan")

    learning_plan = run_skill_gap_planner(
        candidate_name=selected["name"],
        skill_gaps=selected["missing_skills"],
    )

    print(f"\n  Candidate     : {learning_plan['candidate_name']}")
    print(f"  Skill gaps    : {', '.join(learning_plan['skill_gaps'])}")
    print(f"  Timeline      : {learning_plan['timeline_weeks']} weeks")
    print(f"  Resources     : {len(learning_plan['resources'])} curated resources")
    print(f"\n  Week-by-week plan:")
    for week in learning_plan["weekly_plan"][:6]:
        print(f"    {week}")
    if len(learning_plan["weekly_plan"]) > 6:
        print(f"    ... ({len(learning_plan['weekly_plan']) - 6} more weeks)")

    # ── Save report ───────────────────────────────────────────────────────────
    report_path = OUTPUT_DIR / "report.txt"
    _write_report(
        report_path=report_path,
        matched_candidates=matched_candidates,
        selected=selected,
        questions=questions,
        evaluations=evaluations,
        overall_score=overall_score,
        learning_plan=learning_plan,
    )
    print(f"\n  Report saved to: {report_path}")
    print_section("PIPELINE COMPLETE")


def _write_report(
    report_path: Path,
    matched_candidates: list,
    selected: dict,
    questions: list,
    evaluations: list,
    overall_score: int,
    learning_plan: dict,
) -> None:
    lines = [
        "RECRUITMENT AGENTS — PIPELINE REPORT",
        "=" * 60,
        "",
        "CANDIDATE RANKINGS",
        "-" * 40,
    ]
    for i, c in enumerate(matched_candidates, 1):
        lines += [
            f"{i}. {c['name']} — Score: {c['overall_score']}/100 ({c['recommendation']})",
            f"   Matched: {', '.join(c['matched_skills'])}",
            f"   Missing: {', '.join(c['missing_skills'])}",
            "",
        ]

    lines += [
        f"SELECTED CANDIDATE: {selected['name']}",
        "=" * 60,
        "",
        "INTERVIEW QUESTIONS",
        "-" * 40,
    ]
    for q in questions:
        lines.append(f"{q['question_id']} [{q['difficulty'].upper()}] {q['question_text']}")
    lines.append("")

    lines += [
        f"EVALUATION RESULTS — Overall: {overall_score}/100",
        "-" * 40,
    ]
    for ev in evaluations:
        lines += [
            f"{ev['question_id']} Score: {ev['score']}/10",
            f"  Feedback: {ev['feedback']}",
            f"  Improvements: {'; '.join(ev['improvements'])}",
            "",
        ]

    lines += [
        f"LEARNING PLAN — {learning_plan['candidate_name']}",
        "-" * 40,
        f"Duration: {learning_plan['timeline_weeks']} weeks",
        f"Skill gaps: {', '.join(learning_plan['skill_gaps'])}",
        "",
        "Week-by-week schedule:",
    ]
    for week in learning_plan["weekly_plan"]:
        lines.append(f"  {week}")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Recruitment Agents Pipeline")
    parser.add_argument(
        "--candidate",
        type=int,
        default=0,
        choices=[0, 1, 2],
        help="Index of candidate to use for interview (0=top match, 1=second, 2=third)",
    )
    args = parser.parse_args()
    main(target_candidate_index=args.candidate)
