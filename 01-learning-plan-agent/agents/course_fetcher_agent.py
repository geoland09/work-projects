"""
CourseAgent — finds relevant courses for a learner using tool_use.

Given a learner profile, this agent:
1. Searches the catalogue for courses matching the learning goal.
2. Filters out already-completed courses.
3. Returns a list of recommended course IDs.
"""

from __future__ import annotations

import json
import os
from typing import Any

import anthropic
from dotenv import load_dotenv
from pathlib import Path as _Path

_AGENT_DIR = _Path(__file__).parent
# Load capstone root .env first (real key), then project-level .env
load_dotenv(_AGENT_DIR.parent.parent / ".env")
load_dotenv(_AGENT_DIR.parent / ".env")

from tools.lms_tools import search_courses, get_course_details

MODEL = "claude-haiku-4-5-20251001"

SYSTEM_PROMPT = """You are a Course Recommendation Agent for an online learning platform.

Your job is to analyse a learner's profile and recommend the most relevant courses
for their learning goal. You have access to two tools:

- search_courses: search and filter the course catalogue
- get_course_details: retrieve full details for a specific course

Strategy:
1. Use search_courses (with no filters first) to understand what is available.
2. Use search_courses with category/level filters to narrow down.
3. Exclude any courses already completed by the learner.
4. Return your final answer as a JSON object: {"recommended_course_ids": ["id1", "id2", ...]}
   with the 5-10 most relevant course IDs ordered from most foundational to most advanced.
   Do NOT include courses the learner has already completed.
"""

TOOLS: list[dict] = [
    {
        "name": "search_courses",
        "description": "Search and filter the course catalogue by query text, level, or category.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Free-text search against course title and description.",
                },
                "level": {
                    "type": "string",
                    "enum": ["beginner", "intermediate", "advanced"],
                    "description": "Filter by difficulty level.",
                },
                "category": {
                    "type": "string",
                    "description": "Filter by category (e.g. 'Python', 'Machine Learning', 'Data Science').",
                },
                "exclude_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of course IDs to exclude from results.",
                },
            },
            "required": [],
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
                    "description": "The course identifier, e.g. 'py101'.",
                }
            },
            "required": ["course_id"],
        },
    },
]


def _execute_tool(name: str, inputs: dict[str, Any]) -> Any:
    if name == "search_courses":
        return search_courses(**inputs)
    if name == "get_course_details":
        return get_course_details(**inputs)
    return {"error": f"Unknown tool: {name}"}


def _agent_loop(client: anthropic.Anthropic, messages: list[dict]) -> str:
    """Run the agent loop until stop_reason is 'end_turn'. Returns final text."""
    for _ in range(15):  # safety limit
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

    return '{"recommended_course_ids": []}'


def run_course_fetcher_agent(learner_profile: dict) -> list[str]:
    """
    Run the CourseAgent and return a list of recommended course IDs.

    Args:
        learner_profile: Dict with keys: name, current_grade, completed_courses,
                         skill_level, learning_goal.

    Returns:
        List of recommended course IDs (not including already-completed ones).

    Raises:
        RuntimeError: on API or parsing errors.
    """
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set.")

    client = anthropic.Anthropic(api_key=api_key)

    user_message = f"""Here is the learner's profile:

Name: {learner_profile.get('name', 'Unknown')}
Current Grade: {learner_profile.get('current_grade', 'N/A')}
Skill Level: {learner_profile.get('skill_level', 'beginner')}
Learning Goal: {learner_profile.get('learning_goal', 'General improvement')}
Already Completed Courses: {learner_profile.get('completed_courses', [])}

Please search the course catalogue and recommend the most relevant courses
for this learner's goal. Exclude any courses they have already completed.
Return your final answer as JSON: {{"recommended_course_ids": ["id1", "id2", ...]}}
"""

    messages: list[dict] = [{"role": "user", "content": user_message}]

    try:
        final_text = _agent_loop(client, messages)
    except anthropic.APIError as exc:
        raise RuntimeError(f"Anthropic API error in CourseAgent: {exc}") from exc

    # Extract JSON from the response
    try:
        start = final_text.find("{")
        end = final_text.rfind("}") + 1
        if start == -1:
            raise ValueError("No JSON object found in response")
        data = json.loads(final_text[start:end])
        course_ids: list[str] = data.get("recommended_course_ids", [])
        # Safety: remove already-completed courses
        completed = set(learner_profile.get("completed_courses", []))
        return [cid for cid in course_ids if cid not in completed]
    except (json.JSONDecodeError, ValueError) as exc:
        raise RuntimeError(f"Failed to parse CourseAgent response: {exc}\nRaw: {final_text}") from exc
