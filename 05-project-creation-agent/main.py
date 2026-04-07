"""
CLI entry point — run the full pipeline without Streamlit.
Usage: python main.py [path/to/sow.pdf]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from agents.review_orchestrator import ReviewOrchestrator


def main() -> None:
    pdf_path = sys.argv[1] if len(sys.argv) > 1 else "data/sample_sow.pdf"
    pdf_path = Path(pdf_path)

    if not pdf_path.exists():
        print(f"PDF not found: {pdf_path}")
        print("Run: python generate_sample_data.py")
        sys.exit(1)

    print(f"Processing: {pdf_path}")
    orchestrator = ReviewOrchestrator()

    print("\n[1/3] Parsing SoW…")
    enriched, project, errors, project_id = orchestrator.run_pipeline(str(pdf_path))

    print("\n── Extracted & Enriched ──────────────────────────────")
    print(f"  Client:      {enriched.client_name} (ID: {enriched.client_id})")
    print(f"  Title:       {enriched.project_title}")
    print(f"  Budget:      £{enriched.budget:,.0f} {enriched.currency}")
    print(f"  Framework:   {enriched.delivery_framework}")
    print(f"  Team size:   {enriched.team_size}")

    if errors:
        print("\n── Validation errors ─────────────────────────────────")
        for e in errors:
            print(f"  ⚠  {e}")
    else:
        print("\n  ✓ No validation errors")

    print(f"\n[3/3] Draft project created: {project_id}")
    print("\n── Draft Project ─────────────────────────────────────")
    print(json.dumps(project.model_dump(), indent=2))

    if not errors:
        print("\n[submitting]…")
        result = orchestrator.submit(project_id, project)
        print(f"\n✓ Submitted!")
        print(f"  Project ID:  {result.project_id}")
        print(f"  Status:      {result.status}")
        print(f"  URL:         {result.accelerate_url}")
        print(f"  Created at:  {result.created_at}")
    else:
        print("\n⚠  Project NOT submitted due to validation errors.")


if __name__ == "__main__":
    main()
