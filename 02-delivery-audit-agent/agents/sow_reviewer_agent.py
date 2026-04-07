"""SoW Reviewer Agent — validates Statement of Work against a checklist using tool_use."""

import json
import os
import anthropic


VALIDATE_TOOL = {
    "name": "validate_item",
    "description": (
        "Record the validation result for a single checklist item after reviewing the document. "
        "Call this tool once for every checklist item."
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
                    "'pass' if the item is clearly present and complete, "
                    "'partial' if partially addressed or implied but not explicit, "
                    "'fail' if the item is missing or inadequate."
                ),
            },
            "notes": {
                "type": "string",
                "description": "Brief explanation justifying the status (1-2 sentences).",
            },
        },
        "required": ["item_name", "status", "notes"],
    },
}


class SoWReviewerAgent:
    """Validates a Statement of Work document against the sow_checklist using tool_use."""

    def __init__(self, api_key: str | None = None):
        self.client = anthropic.Anthropic(api_key=api_key or os.environ["ANTHROPIC_API_KEY"])
        self.model = "claude-haiku-4-5-20251001"

    def review(self, sow_content: str, checklist: list[str]) -> dict:
        """
        Run the SoW review.

        Returns:
            {
                "items": [{"item_name": str, "status": str, "notes": str}, ...],
                "score": float,   # 0-100
                "error": str | None
            }
        """
        try:
            checklist_str = "\n".join(f"- {item}" for item in checklist)
            system_prompt = (
                "You are an expert project delivery auditor specialising in Statements of Work. "
                "Your task is to review the provided SoW document and validate each item in the "
                "checklist by calling the validate_item tool once per item. Be thorough but fair: "
                "give 'pass' only when the item is clearly and explicitly addressed, 'partial' when "
                "it is implied or partially covered, and 'fail' when it is absent or wholly inadequate."
            )
            user_message = (
                f"Please review the following Statement of Work document against these checklist items:\n\n"
                f"CHECKLIST:\n{checklist_str}\n\n"
                f"DOCUMENT:\n{sow_content}\n\n"
                f"Call validate_item once for each checklist item above."
            )

            messages = [{"role": "user", "content": user_message}]
            results = []

            # Agentic loop — keep calling until all items are validated or model stops
            while len(results) < len(checklist):
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=4096,
                    system=system_prompt,
                    tools=[VALIDATE_TOOL],
                    messages=messages,
                )

                # Collect any tool uses from this response
                tool_uses = [b for b in response.content if b.type == "tool_use"]
                for tool_use in tool_uses:
                    if tool_use.name == "validate_item":
                        results.append(tool_use.input)

                # If the model wants to keep calling tools, feed back tool results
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
                    # Model finished (end_turn or max_tokens)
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
