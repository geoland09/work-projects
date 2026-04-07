"""
main.py — End-to-end runner for the Learning Plan Agent pipeline.

Pipeline:
  1. CourseAgent       → recommends relevant courses
  2. PrereqResolverAgent → resolves full prerequisite chain in order
  3. PlanGeneratorAgent  → generates week-by-week Markdown plan

Usage:
    python main.py
    python main.py --profile data/sample_learner_profile.json
"""

from __future__ import annotations

import argparse
import json
import sys
import io
from datetime import datetime
from pathlib import Path

# Force UTF-8 output on Windows so emojis in the generated plan print correctly
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from dotenv import load_dotenv

# Load parent capstone .env first (has real API key), then project-level .env.
# load_dotenv uses setdefault semantics, so first value for a key wins.
load_dotenv(Path(__file__).parent.parent / ".env")
load_dotenv(Path(__file__).parent / ".env")

from agents import (
    run_course_fetcher_agent,
    run_prereq_resolver_agent,
    run_plan_generator_agent,
)
from utils.pdf_export import export_plan_to_pdf

OUTPUT_DIR = Path(__file__).parent / "output"


def load_profile(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_plan(plan_markdown: str, learner_name: str) -> tuple[Path, Path]:
    OUTPUT_DIR.mkdir(exist_ok=True)
    safe_name = learner_name.lower().replace(" ", "_")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Markdown — timestamped + stable latest
    md_path = OUTPUT_DIR / f"learning_plan_{safe_name}_{timestamp}.md"
    md_path.write_text(plan_markdown, encoding="utf-8")
    (OUTPUT_DIR / "learning_plan.md").write_text(plan_markdown, encoding="utf-8")

    # PDF — timestamped + stable latest
    pdf_path = OUTPUT_DIR / f"learning_plan_{safe_name}_{timestamp}.pdf"
    export_plan_to_pdf(plan_markdown, pdf_path)
    export_plan_to_pdf(plan_markdown, OUTPUT_DIR / "learning_plan.pdf")

    return md_path, pdf_path


def print_section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print("="*60)


def main(profile_path: str | None = None) -> None:
    # Load learner profile
    if profile_path is None:
        profile_path = Path(__file__).parent / "data" / "sample_learner_profile.json"
    profile = load_profile(profile_path)

    learner_name = profile.get("name", "Learner")
    print(f"\n Learning Plan Agent")
    print(f"  Learner : {learner_name}")
    print(f"  Goal    : {profile.get('learning_goal', 'N/A')}")

    # -------------------------------------------------------------------------
    # Step 1 — CourseAgent
    # -------------------------------------------------------------------------
    print_section("Step 1/3 — CourseAgent: Finding relevant courses")
    try:
        recommended_ids = run_course_fetcher_agent(profile)
    except RuntimeError as exc:
        print(f"[ERROR] CourseAgent failed: {exc}", file=sys.stderr)
        sys.exit(1)

    if not recommended_ids:
        print("No courses recommended. The learner may have completed everything!")
        sys.exit(0)

    print(f"Recommended course IDs ({len(recommended_ids)}):")
    for cid in recommended_ids:
        print(f"  • {cid}")

    # -------------------------------------------------------------------------
    # Step 2 — PrereqResolverAgent
    # -------------------------------------------------------------------------
    print_section("Step 2/3 — PrereqResolverAgent: Resolving prerequisite chain")
    try:
        prereq_result = run_prereq_resolver_agent(
            target_course_ids=recommended_ids,
            completed_course_ids=profile.get("completed_courses", []),
        )
    except RuntimeError as exc:
        print(f"[ERROR] PrereqResolverAgent failed: {exc}", file=sys.stderr)
        sys.exit(1)

    ordered_ids = prereq_result.get("ordered_course_ids", [])
    explanation = prereq_result.get("explanation", "")

    print(f"Ordered prerequisite chain ({len(ordered_ids)} courses):")
    for i, cid in enumerate(ordered_ids, 1):
        print(f"  {i:2}. {cid}")
    if explanation:
        print(f"\nExplanation: {explanation}")

    # -------------------------------------------------------------------------
    # Step 3 — PlanGeneratorAgent
    # -------------------------------------------------------------------------
    print_section("Step 3/3 — PlanGeneratorAgent: Generating week-by-week plan")
    try:
        plan_markdown = run_plan_generator_agent(
            ordered_course_ids=ordered_ids,
            learner_profile=profile,
            prereq_explanation=explanation,
        )
    except RuntimeError as exc:
        print(f"[ERROR] PlanGeneratorAgent failed: {exc}", file=sys.stderr)
        sys.exit(1)

    # -------------------------------------------------------------------------
    # Output
    # -------------------------------------------------------------------------
    print_section("Generated Learning Plan")
    print(plan_markdown)

    md_path, pdf_path = save_plan(plan_markdown, learner_name)
    print(f"\n Markdown : {md_path}")
    print(f"   PDF     : {pdf_path}")
    print(f"   (stable copies: output/learning_plan.md  |  output/learning_plan.pdf)\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Learning Plan Agent")
    parser.add_argument(
        "--profile",
        help="Path to learner profile JSON (default: data/sample_learner_profile.json)",
        default=None,
    )
    args = parser.parse_args()
    main(profile_path=args.profile)
