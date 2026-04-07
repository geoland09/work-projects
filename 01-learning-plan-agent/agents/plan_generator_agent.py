"""
PlanGeneratorAgent — creates a week-by-week learning plan.

Given an ordered list of courses and a learner profile, this agent:
1. Uses create_weekly_plan to schedule the courses.
2. Formats the schedule into a readable markdown plan.
3. Returns the plan as a markdown string.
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

from tools.lms_tools import create_weekly_plan, get_course_details

MODEL = "claude-haiku-4-5-20251001"

SYSTEM_PROMPT = """You are a Learning Plan Generator Agent for an online learning platform.

Your job is to take an ordered list of courses (prerequisites already resolved)
and a learner profile, and produce a detailed week-by-week study plan.

You have access to two tools:
- create_weekly_plan: schedules courses into weeks based on hours/week
- get_course_details: look up details for a specific course

Strategy:
1. Call create_weekly_plan with the ordered course IDs and appropriate hours_per_week
   (use 10 hours/week as default, adjust based on learner grade: A→15, B→10, C→8, D→6).
2. Review the generated schedule and optionally call get_course_details for context.
3. Return a beautifully formatted Markdown learning plan as your final text response.
   DO NOT wrap it in JSON — just return the Markdown directly.

The Markdown plan must include:
- A header with the learner's name and goal
- A summary table: total courses, total hours, estimated completion date
- Each week as a section (## Week N — date) listing courses with hours
- A "Tips for Success" section at the end with 3-5 motivational, actionable tips
"""

TOOLS: list[dict] = [
    {
        "name": "create_weekly_plan",
        "description": (
            "Schedule an ordered list of courses into a week-by-week plan "
            "based on the learner's available study hours per week."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "course_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Ordered list of course IDs (prerequisites first).",
                },
                "hours_per_week": {
                    "type": "integer",
                    "description": "Study hours the learner can commit per week.",
                },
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
    if name == "create_weekly_plan":
        # Always use today as start date — never let the model supply one
        inputs = {k: v for k, v in inputs.items() if k != "start_date"}
        return create_weekly_plan(**inputs)
    if name == "get_course_details":
        return get_course_details(**inputs)
    return {"error": f"Unknown tool: {name}"}


def _agent_loop(client: anthropic.Anthropic, messages: list[dict]) -> str:
    for _ in range(15):
        response = client.messages.create(
            model=MODEL,
            max_tokens=8096,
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

    return "# Learning Plan\n\nError: maximum iterations reached."


def run_plan_generator_agent(
    ordered_course_ids: list[str],
    learner_profile: dict,
    prereq_explanation: str = "",
) -> str:
    """
    Run the PlanGeneratorAgent.

    Args:
        ordered_course_ids: Courses in dependency order (prerequisites first).
        learner_profile: The learner's profile dict.
        prereq_explanation: Optional explanation of the prereq chain from the previous agent.

    Returns:
        Markdown string containing the full learning plan.
    """
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set.")

    client = anthropic.Anthropic(api_key=api_key)

    grade = learner_profile.get("current_grade", "B")
    hours_map = {"A": 15, "B": 10, "C": 8, "D": 6}
    hours_per_week = hours_map.get(grade.upper(), 10)

    user_message = f"""Please generate a week-by-week learning plan for this learner:

Name: {learner_profile.get('name', 'Learner')}
Current Grade: {grade}
Skill Level: {learner_profile.get('skill_level', 'beginner')}
Learning Goal: {learner_profile.get('learning_goal', 'General improvement')}
Suggested Study Hours/Week: {hours_per_week} (based on grade {grade})

Ordered courses to complete (prerequisites already resolved, in study order):
{ordered_course_ids}

Prerequisite chain explanation:
{prereq_explanation or 'N/A'}

Use create_weekly_plan with hours_per_week={hours_per_week} and these course IDs.
Then return a beautifully formatted Markdown learning plan (not JSON).
"""

    messages: list[dict] = [{"role": "user", "content": user_message}]

    try:
        plan_markdown = _agent_loop(client, messages)
    except anthropic.APIError as exc:
        raise RuntimeError(f"Anthropic API error in PlanGeneratorAgent: {exc}") from exc

    return plan_markdown
