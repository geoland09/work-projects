#!/usr/bin/env python3
"""CLI entry point -- runs the delivery audit against the sample data files."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Load .env from this file's directory
load_dotenv(Path(__file__).parent / ".env")

from agents import OrchestratorAgent


DATA_DIR = Path(__file__).parent / "data"


def _read(filename: str) -> str:
    return (DATA_DIR / filename).read_text(encoding="utf-8")


def _print_section(title: str, items: list[dict]):
    STATUS_ICONS = {"pass": "[PASS]", "partial": "[PARTIAL]", "fail": "[FAIL]"}
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")
    for item in items:
        icon = STATUS_ICONS.get(item.get("status", "fail"), "[?]")
        print(f"  {icon} {item['item_name']}")
        print(f"         {item.get('notes', '')}")


def main():
    print("\nDelivery Audit Agent -- CLI Mode")
    print("Loading sample documents from data/ directory...\n")

    sow_content = _read("sample_sow.txt")
    plan_content = _read("sample_project_plan.txt")
    risk_content = _read("sample_risk_register.txt")

    orchestrator = OrchestratorAgent()

    def progress(msg: str):
        print(f"  >> {msg}")

    result = orchestrator.run_audit(
        sow_content=sow_content,
        plan_content=plan_content,
        risk_content=risk_content,
        progress_callback=progress,
    )

    # Per-document breakdown
    _print_section("STATEMENT OF WORK -- Checklist Results", result["sow_result"]["items"])
    print(f"\n  SoW Score: {result['sow_score']:.1f}/100")

    _print_section("PROJECT PLAN -- Checklist Results", result["plan_result"]["items"])
    print(f"\n  Project Plan Score: {result['plan_score']:.1f}/100")

    _print_section("RISK REGISTER -- Checklist Results", result["risk_result"]["items"])
    print(f"\n  Risk Register Score: {result['risk_score']:.1f}/100")

    # Overall results
    print(f"\n{'='*60}")
    print(f"  OVERALL AUDIT SCORE: {result['overall_score']:.1f}/100")
    print(f"{'='*60}")

    if result["critical_failures"]:
        print(f"\n  CRITICAL FAILURES ({len(result['critical_failures'])}):")
        for failure in result["critical_failures"]:
            print(f"    - {failure}")

    print(f"\n  EXECUTIVE SUMMARY\n")
    print(result["executive_summary"])

    if result.get("error"):
        print(f"\n  ERROR: {result['error']}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
