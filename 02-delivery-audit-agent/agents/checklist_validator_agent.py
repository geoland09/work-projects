"""Checklist Validator Agent — aggregates reviewer results, computes overall score, generates summary."""

import json
import os
import anthropic


class ChecklistValidatorAgent:
    """
    Receives structured results from all three reviewer agents, computes an overall audit score,
    identifies critical failures, and generates an executive summary via the Anthropic API.
    """

    def __init__(self, api_key: str | None = None):
        self.client = anthropic.Anthropic(api_key=api_key or os.environ["ANTHROPIC_API_KEY"])
        self.model = "claude-haiku-4-5-20251001"

    def validate(
        self,
        sow_result: dict,
        plan_result: dict,
        risk_result: dict,
    ) -> dict:
        """
        Aggregate results and generate executive summary.

        Args:
            sow_result: Output from SoWReviewerAgent.review()
            plan_result: Output from ProjectPlanReviewerAgent.review()
            risk_result: Output from RiskRegisterReviewerAgent.review()

        Returns:
            {
                "overall_score": float,           # 0-100
                "sow_score": float,
                "plan_score": float,
                "risk_score": float,
                "critical_failures": list[str],   # item names with status='fail'
                "executive_summary": str,
                "error": str | None
            }
        """
        try:
            # Compute weighted overall score (equal weight across three documents)
            sow_score = sow_result.get("score", 0.0)
            plan_score = plan_result.get("score", 0.0)
            risk_score = risk_result.get("score", 0.0)
            overall_score = round((sow_score + plan_score + risk_score) / 3, 1)

            # Identify critical failures (status == 'fail') across all documents
            critical_failures = []
            for label, result in [
                ("SoW", sow_result),
                ("Project Plan", plan_result),
                ("Risk Register", risk_result),
            ]:
                for item in result.get("items", []):
                    if item.get("status") == "fail":
                        critical_failures.append(f"[{label}] {item['item_name']}: {item.get('notes', '')}")

            # Build a structured summary payload for the LLM
            summary_payload = {
                "overall_score": overall_score,
                "sow_score": sow_score,
                "project_plan_score": plan_score,
                "risk_register_score": risk_score,
                "critical_failures_count": len(critical_failures),
                "critical_failures": critical_failures,
                "sow_items": sow_result.get("items", []),
                "project_plan_items": plan_result.get("items", []),
                "risk_register_items": risk_result.get("items", []),
            }

            system_prompt = (
                "You are a senior delivery assurance consultant. Based on the provided audit data, "
                "write a concise executive summary (3-5 paragraphs) that:\n"
                "1. States the overall audit score and what it means for project readiness\n"
                "2. Highlights the strongest areas across the three documents\n"
                "3. Calls out the most critical gaps and why they matter\n"
                "4. Provides 2-3 clear, actionable recommendations\n"
                "Be direct, professional, and specific — reference actual checklist items."
            )
            user_message = (
                f"Here is the full audit result data:\n\n"
                f"```json\n{json.dumps(summary_payload, indent=2)}\n```\n\n"
                f"Please write the executive summary."
            )

            response = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=system_prompt,
                messages=[{"role": "user", "content": user_message}],
            )

            executive_summary = response.content[0].text if response.content else "Summary unavailable."

            return {
                "overall_score": overall_score,
                "sow_score": sow_score,
                "plan_score": plan_score,
                "risk_score": risk_score,
                "critical_failures": critical_failures,
                "executive_summary": executive_summary,
                "error": None,
            }

        except Exception as exc:
            return {
                "overall_score": 0.0,
                "sow_score": 0.0,
                "plan_score": 0.0,
                "risk_score": 0.0,
                "critical_failures": [],
                "executive_summary": "",
                "error": str(exc),
            }
