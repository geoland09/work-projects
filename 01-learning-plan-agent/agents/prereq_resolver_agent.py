"""
PrereqResolverAgent — resolves the full prerequisite chain for a set of courses.

Given a list of target course IDs, this agent:
1. Looks up direct prerequisites for each course.
2. Recursively resolves the full dependency graph.
3. Returns a topologically sorted list (prerequisites first).
"""

from __future__ import annotations

import json
import os
from typing import Any

import anthropic
from dotenv import load_dotenv
from pathlib import Path as _Path

_AGENT_DIR = _Path(__file__).parent
load_dotenv(_AGENT_DIR.parent.parent / ".env")
load_dotenv(_AGENT_DIR.parent / ".env")

from tools.lms_tools import get_prerequisites, resolve_prereq_chain, get_course_details

MODEL = "claude-haiku-4-5-20251001"

SYSTEM_PROMPT = """You are a Prerequisite Resolver Agent for an online learning platform.

Your job is to resolve the full prerequisite chain for a list of target courses,
so a learner knows exactly what order to study in — with no missing dependencies.

You have access to three tools:
- get_prerequisites: get direct prerequisites for a single course
- resolve_prereq_chain: perform a full topological sort for a list of course IDs
- get_course_details: get full details for a single course

Strategy:
1. Call resolve_prereq_chain with the full list of target course IDs — this does the
   heavy lifting of the topological sort.
2. Optionally call get_course_details or get_prerequisites to verify or explain the chain.
3. Return your final answer as a JSON object:
   {
     "ordered_course_ids": ["id1", "id2", ...],
     "explanation": "Brief explanation of the learning path"
   }
   The IDs must be in dependency order: prerequisites first, target courses last.
   Exclude any course IDs that the learner has already completed.
"""

TOOLS: list[dict] = [
    {
        "name": "get_prerequisites",
        "description": "Get the direct prerequisites for a specific course.",
        "input_schema": {
            "type": "object",
            "properties": {
                "course_id": {
                    "type": "string",
                    "description": "The course ID to look up prerequisites for.",
                }
            },
            "required": ["course_id"],
        },
    },
    {
        "name": "resolve_prereq_chain",
        "description": (
            "Perform a full topological sort of the given course IDs, "
            "including all transitive prerequisites. Returns courses in "
            "dependency order (prerequisites first)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "course_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of target course IDs to resolve.",
                }
            },
            "required": ["course_ids"],
        },
    },
    {
        "name": "get_course_details",
        "description": "Get full details for a single course by its ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "course_id": {
                    "type": "string",
                    "description": "The course identifier.",
                }
            },
            "required": ["course_id"],
        },
    },
]


def _execute_tool(name: str, inputs: dict[str, Any]) -> Any:
    if name == "get_prerequisites":
        return get_prerequisites(**inputs)
    if name == "resolve_prereq_chain":
        return resolve_prereq_chain(**inputs)
    if name == "get_course_details":
        return get_course_details(**inputs)
    return {"error": f"Unknown tool: {name}"}


def _agent_loop(client: anthropic.Anthropic, messages: list[dict]) -> str:
    for _ in range(15):
        response = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            for block in response.content:
                if hasattr(block, "type") and block.type == "text":
                    return block.text
            return ""

        if response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if hasattr(block, "type") and block.type == "tool_use":
                    result = _execute_tool(block.name, block.input)
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": json.dumps(result, default=str),
                        }
                    )
            messages.append({"role": "user", "content": tool_results})

    return '{"ordered_course_ids": [], "explanation": "Max iterations reached."}'


def run_prereq_resolver_agent(
    target_course_ids: list[str],
    completed_course_ids: list[str] | None = None,
) -> dict:
    """
    Run the PrereqResolverAgent.

    Args:
        target_course_ids: Courses the learner wants to reach.
        completed_course_ids: Courses the learner has already finished (will be excluded).

    Returns:
        Dict with 'ordered_course_ids' (list[str]) and 'explanation' (str).
    """
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set.")

    client = anthropic.Anthropic(api_key=api_key)
    completed = set(completed_course_ids or [])

    user_message = f"""The learner wants to study these courses (in no particular order yet):
{target_course_ids}

Courses already completed (exclude these from the final list):
{list(completed)}

Please resolve the full prerequisite chain so the learner knows the correct
study order from scratch. Return JSON:
{{
  "ordered_course_ids": ["id1", "id2", ...],
  "explanation": "..."
}}
"""

    messages: list[dict] = [{"role": "user", "content": user_message}]

    try:
        final_text = _agent_loop(client, messages)
    except anthropic.APIError as exc:
        raise RuntimeError(f"Anthropic API error in PrereqResolverAgent: {exc}") from exc

    try:
        start = final_text.find("{")
        end = final_text.rfind("}") + 1
        if start == -1:
            raise ValueError("No JSON object found")
        data = json.loads(final_text[start:end])
        # Remove already-completed courses
        data["ordered_course_ids"] = [
            cid for cid in data.get("ordered_course_ids", []) if cid not in completed
        ]
        return data
    except (json.JSONDecodeError, ValueError) as exc:
        raise RuntimeError(
            f"Failed to parse PrereqResolverAgent response: {exc}\nRaw: {final_text}"
        ) from exc
