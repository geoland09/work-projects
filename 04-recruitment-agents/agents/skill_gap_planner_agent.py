"""
Agent 4: SkillGapPlannerAgent
Creates a personalised week-by-week learning plan based on a candidate's
skill gaps, drawing from the curated learning_resources.json catalogue.
"""

import os
import json
from pathlib import Path
from autogen import AssistantAgent, UserProxyAgent, register_function

from models.schemas import LearningPlan


# ─── LLM Configuration ────────────────────────────────────────────────────────

def get_llm_config() -> dict:
    return {
        "config_list": [
            {
                "model": "claude-haiku-4-5-20251001",
                "api_key": os.environ["ANTHROPIC_API_KEY"],
                "api_type": "anthropic",
            }
        ],
        "temperature": 0.2,
    }


# ─── Resource Loader ───────────────────────────────────────────────────────────

def _load_resources() -> list[dict]:
    """Load learning resources from data/learning_resources.json."""
    resources_path = Path(__file__).parent.parent / "data" / "learning_resources.json"
    try:
        with open(resources_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


# ─── Tool Function ─────────────────────────────────────────────────────────────

def build_learning_plan(
    candidate_name: str,
    skill_gaps: list,
    available_resources: list,
) -> dict:
    """
    Build a personalised learning plan for a candidate based on their skill gaps.
    Filters available_resources to those relevant to the skill gaps,
    creates a realistic week-by-week schedule, and returns a LearningPlan dict.
    """
    # ── Filter relevant resources ─────────────────────────────────────────────
    skill_gaps_lower = [s.lower() for s in skill_gaps]

    def is_relevant(resource: dict) -> bool:
        res_skill = resource.get("skill", "").lower()
        return any(
            res_skill in gap or gap in res_skill
            for gap in skill_gaps_lower
        )

    relevant = [r for r in available_resources if is_relevant(r)]

    # If nothing matched exactly, include all resources as a fallback
    if not relevant:
        relevant = available_resources[:10]

    # ── Sort: beginner → intermediate → advanced ──────────────────────────────
    level_order = {"beginner": 0, "intermediate": 1, "advanced": 2}
    relevant.sort(key=lambda r: level_order.get(r.get("level", "beginner"), 0))

    # ── Compute timeline ──────────────────────────────────────────────────────
    total_hours = sum(r.get("duration_hours", 5) for r in relevant)
    # Assume 8 hours of study per week
    timeline_weeks = max(4, min(24, round(total_hours / 8)))

    # ── Build week-by-week plan ───────────────────────────────────────────────
    weekly_plan = _build_weekly_schedule(relevant, skill_gaps, timeline_weeks)

    try:
        plan = LearningPlan(
            candidate_name=candidate_name,
            skill_gaps=skill_gaps,
            resources=relevant,
            timeline_weeks=timeline_weeks,
            weekly_plan=weekly_plan,
        )
        return plan.model_dump()
    except Exception as exc:
        return {
            "candidate_name": candidate_name,
            "skill_gaps": skill_gaps,
            "resources": relevant,
            "timeline_weeks": timeline_weeks,
            "weekly_plan": weekly_plan,
            "error": str(exc),
        }


def _build_weekly_schedule(
    resources: list[dict],
    skill_gaps: list[str],
    total_weeks: int,
) -> list[str]:
    """Generate a week-by-week learning schedule string list."""
    weekly_plan: list[str] = []

    # Distribute resources across weeks
    hours_per_week = 8
    week_budget = hours_per_week
    current_week_resources: list[str] = []
    week_num = 1

    for resource in resources:
        hours = resource.get("duration_hours", 5)
        name = resource.get("resource_name", "Unknown resource")
        rtype = resource.get("type", "course")
        level = resource.get("level", "beginner")
        skill = resource.get("skill", "")

        # How many weeks does this resource span?
        weeks_needed = max(1, round(hours / hours_per_week))

        if weeks_needed == 1:
            current_week_resources.append(f"{name} ({skill}, {rtype}, ~{hours}h)")
            if len(current_week_resources) >= 2:
                weekly_plan.append(
                    f"Week {week_num}: {' | '.join(current_week_resources)}"
                )
                current_week_resources = []
                week_num += 1
        else:
            if current_week_resources:
                weekly_plan.append(
                    f"Week {week_num}: {' | '.join(current_week_resources)}"
                )
                current_week_resources = []
                week_num += 1

            for w in range(weeks_needed):
                part = f"Part {w+1}/{weeks_needed}"
                weekly_plan.append(
                    f"Week {week_num}: {name} — {part} ({skill}, {level})"
                )
                week_num += 1

        if week_num > total_weeks:
            break

    if current_week_resources:
        weekly_plan.append(
            f"Week {week_num}: {' | '.join(current_week_resources)}"
        )
        week_num += 1

    # Fill remaining weeks with practice/project work
    practice_topics = skill_gaps + ["portfolio project", "mock interviews", "code review practice"]
    idx = 0
    while week_num <= total_weeks:
        topic = practice_topics[idx % len(practice_topics)]
        weekly_plan.append(
            f"Week {week_num}: Practice & consolidation — {topic} (hands-on exercises)"
        )
        week_num += 1
        idx += 1

    return weekly_plan[:total_weeks]


# ─── Agent Runner ──────────────────────────────────────────────────────────────

def run_skill_gap_planner(
    candidate_name: str,
    skill_gaps: list[str],
) -> dict:
    """
    Run the SkillGapPlanner agent.
    Loads learning resources from file, then calls the agent to build a plan.
    Returns a LearningPlan dict.
    """
    llm_config = get_llm_config()
    available_resources = _load_resources()

    assistant = AssistantAgent(
        name="SkillGapPlanner",
        system_message=(
            "You are an expert learning & development consultant specialising in "
            "upskilling software engineers. Your task is to create a personalised, "
            "realistic learning plan for a candidate based on their skill gaps. "
            "Call the build_learning_plan tool with the candidate's name, skill gaps, "
            "and the available resources. The plan should be practical, structured, "
            "and achievable within a reasonable timeframe. "
            "Reply TERMINATE once the plan has been created."
        ),
        llm_config=llm_config,
    )

    user_proxy = UserProxyAgent(
        name="L_D_Manager",
        human_input_mode="NEVER",
        max_consecutive_auto_reply=6,
        code_execution_config=False,
        is_termination_msg=lambda msg: "TERMINATE" in (msg.get("content") or ""),
    )

    register_function(
        build_learning_plan,
        caller=assistant,
        executor=user_proxy,
        name="build_learning_plan",
        description=(
            "Build a personalised week-by-week learning plan for a candidate. "
            "Filters available resources to those matching the skill gaps and "
            "creates a realistic schedule. Returns a LearningPlan dict."
        ),
    )

    skills_str = ", ".join(skill_gaps) if skill_gaps else "general backend development"
    resources_summary = (
        f"{len(available_resources)} curated resources covering: "
        + ", ".join(set(r.get("skill", "") for r in available_resources))
    )

    message = (
        f"Create a personalised learning plan for {candidate_name}.\n\n"
        f"Skill gaps to address: {skills_str}\n\n"
        f"Available resources: {resources_summary}\n\n"
        f"Please call build_learning_plan with:\n"
        f"- candidate_name: '{candidate_name}'\n"
        f"- skill_gaps: {skill_gaps}\n"
        f"- available_resources: (the full list of {len(available_resources)} resources)\n\n"
        f"The plan should be realistic — assume 8 hours of study per week."
    )

    user_proxy.initiate_chat(
        assistant,
        message=message,
        max_turns=4,
    )

    # ── Generate plan directly for guaranteed schema validity ─────────────────
    plan = build_learning_plan(
        candidate_name=candidate_name,
        skill_gaps=skill_gaps,
        available_resources=available_resources,
    )
    return plan
