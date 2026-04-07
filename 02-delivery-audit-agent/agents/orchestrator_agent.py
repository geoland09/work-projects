"""Orchestrator Agent — runs the three reviewer agents in parallel, then calls ChecklistValidatorAgent."""

import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed, Future
from pathlib import Path

from .sow_reviewer_agent import SoWReviewerAgent
from .project_plan_reviewer_agent import ProjectPlanReviewerAgent
from .risk_register_reviewer_agent import RiskRegisterReviewerAgent
from .checklist_validator_agent import ChecklistValidatorAgent


def _load_checklist() -> dict:
    checklist_path = Path(__file__).parent.parent / "data" / "audit_checklist.json"
    with open(checklist_path, "r", encoding="utf-8") as f:
        return json.load(f)


class OrchestratorAgent:
    """
    Coordinates the full delivery audit pipeline:
      1. Runs SoWReviewer, ProjectPlanReviewer, RiskRegisterReviewer IN PARALLEL
      2. Passes all results to ChecklistValidatorAgent for final scoring + summary
    """

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self.checklist = _load_checklist()

    def run_audit(
        self,
        sow_content: str,
        plan_content: str,
        risk_content: str,
        progress_callback=None,
    ) -> dict:
        """
        Execute the full audit pipeline.

        Args:
            sow_content: Text content of the Statement of Work
            plan_content: Text content of the Project Plan
            risk_content: Text content of the Risk Register
            progress_callback: Optional callable(message: str) for status updates

        Returns:
            Full audit result dict from ChecklistValidatorAgent.validate()
            with additional keys: sow_result, plan_result, risk_result
        """

        def log(msg: str):
            if progress_callback:
                progress_callback(msg)

        log("Starting parallel review of all three documents...")

        sow_reviewer = SoWReviewerAgent(api_key=self.api_key)
        plan_reviewer = ProjectPlanReviewerAgent(api_key=self.api_key)
        risk_reviewer = RiskRegisterReviewerAgent(api_key=self.api_key)

        tasks = {
            "sow": (sow_reviewer.review, sow_content, self.checklist["sow_checklist"]),
            "plan": (plan_reviewer.review, plan_content, self.checklist["project_plan_checklist"]),
            "risk": (risk_reviewer.review, risk_content, self.checklist["risk_register_checklist"]),
        }

        results: dict[str, dict] = {}

        with ThreadPoolExecutor(max_workers=3) as executor:
            future_to_key: dict[Future, str] = {
                executor.submit(fn, content, checklist): key
                for key, (fn, content, checklist) in tasks.items()
            }

            for future in as_completed(future_to_key):
                key = future_to_key[future]
                try:
                    results[key] = future.result()
                    label = {"sow": "SoW", "plan": "Project Plan", "risk": "Risk Register"}[key]
                    score = results[key].get("score", 0.0)
                    log(f"{label} review complete — score: {score:.1f}/100")
                except Exception as exc:
                    results[key] = {"items": [], "score": 0.0, "error": str(exc)}
                    log(f"ERROR reviewing {key}: {exc}")

        log("All reviews complete. Running final validation and generating executive summary...")

        validator = ChecklistValidatorAgent(api_key=self.api_key)
        final_result = validator.validate(
            sow_result=results.get("sow", {"items": [], "score": 0.0}),
            plan_result=results.get("plan", {"items": [], "score": 0.0}),
            risk_result=results.get("risk", {"items": [], "score": 0.0}),
        )

        # Attach individual results for the UI to render per-document breakdowns
        final_result["sow_result"] = results.get("sow", {"items": [], "score": 0.0})
        final_result["plan_result"] = results.get("plan", {"items": [], "score": 0.0})
        final_result["risk_result"] = results.get("risk", {"items": [], "score": 0.0})

        log(f"Audit complete. Overall score: {final_result['overall_score']:.1f}/100")
        return final_result
