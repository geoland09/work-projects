"""Risk Register Reviewer Agent — validates a risk register against a checklist using tool_use."""

import os
import anthropic


VALIDATE_TOOL = {
    "name": "validate_item",
    "description": (
        "Record the validation result for a single checklist item after reviewing the document. "
        "Call this tool once for every checklist item. For risk register items, assess whether "
        "ALL risks in the register satisfy the item — if any risk fails the criterion, "
        "the overall status should reflect that."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "item_name": {
                "type": "string",
                "description": "Exact name of the checklist item being validated.",
            },
            "status": {
                "type": "string",
                "enum": ["pass", "fail", "partial"],
                "description": (
                    "'pass' if all risks satisfy this criterion, "
                    "'partial' if some risks satisfy it but others do not, "
                    "'fail' if the criterion is consistently missing."
                ),
            },
            "notes": {
                "type": "string",
                "description": "Brief explanation justifying the status, referencing specific risks if helpful.",
            },
        },
        "required": ["item_name", "status", "notes"],
    },
}


class RiskRegisterReviewerAgent:
    """Validates a risk register document against the risk_register_checklist using tool_use."""

    def __init__(self, api_key: str | None = None):
        self.client = anthropic.Anthropic(api_key=api_key or os.environ["ANTHROPIC_API_KEY"])
        self.model = "claude-haiku-4-5-20251001"

    def review(self, risk_content: str, checklist: list[str]) -> dict:
        """
        Run the risk register review.

        Returns:
            {
                "items": [{"item_name": str, "status": str, "notes": str}, ...],
                "score": float,
                "error": str | None
            }
        """
        try:
            checklist_str = "\n".join(f"- {item}" for item in checklist)
            system_prompt = (
                "You are an expert project delivery auditor specialising in risk management. "
                "Review the provided risk register and validate each checklist item across ALL risks "
                "by calling validate_item once per checklist item. Consider the register holistically: "
                "if a criterion is met for some risks but not others, use 'partial'."
            )
            user_message = (
                f"Please review the following risk register against these checklist items:\n\n"
                f"CHECKLIST:\n{checklist_str}\n\n"
                f"DOCUMENT:\n{risk_content}\n\n"
                f"Call validate_item once for each checklist item above."
            )

            messages = [{"role": "user", "content": user_message}]
            results = []

            while len(results) < len(checklist):
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=4096,
                    system=system_prompt,
                    tools=[VALIDATE_TOOL],
                    messages=messages,
                )

                tool_uses = [b for b in response.content if b.type == "tool_use"]
                for tool_use in tool_uses:
                    if tool_use.name == "validate_item":
                        results.append(tool_use.input)

                if response.stop_reason == "tool_use":
                    tool_results = [
                        {
                            "type": "tool_result",
                            "tool_use_id": tu.id,
                            "content": "Recorded.",
                        }
                        for tu in tool_uses
                    ]
                    messages.append({"role": "assistant", "content": response.content})
                    messages.append({"role": "user", "content": tool_results})
                else:
                    break

            score = _compute_score(results)
            return {"items": results, "score": score, "error": None}

        except Exception as exc:
            return {"items": [], "score": 0.0, "error": str(exc)}


def _compute_score(items: list[dict]) -> float:
    if not items:
        return 0.0
    points = sum(1.0 if i["status"] == "pass" else 0.5 if i["status"] == "partial" else 0.0 for i in items)
    return round((points / len(items)) * 100, 1)
