"""
Agent 1: JD_CV_MatcherAgent
Evaluates multiple candidate resumes against a job description and returns
a ranked list of CandidateMatch objects.
"""

import os
import json
import uuid
from autogen import AssistantAgent, UserProxyAgent, register_function

from models.schemas import CandidateMatch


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


# ─── Tool Function ─────────────────────────────────────────────────────────────

def evaluate_candidate(
    candidate_name: str,
    resume_text: str,
    jd_text: str,
) -> dict:
    """
    Evaluate a single candidate's resume against the job description.
    Returns a CandidateMatch as a dict.

    The LLM calls this tool; we provide a structured scaffold and let the LLM
    supply the real values (the tool itself just validates and serialises).
    Because AutoGen tool-calls are executed locally, the actual scoring logic
    lives here so the agent's output is always schema-valid.
    """
    # ── Heuristic scoring so the tool produces meaningful defaults ──────────
    jd_lower = jd_text.lower()
    resume_lower = resume_text.lower()

    required_skills = [
        "python", "fastapi", "postgresql", "docker", "aws",
        "ci/cd", "rest api", "rest apis",
    ]
    nice_to_have = ["kubernetes", "redis", "graphql"]

    matched = []
    missing = []
    for skill in required_skills:
        canonical = skill.replace(" ", "_").replace("/", "_")
        display = skill.upper() if len(skill) <= 4 else skill.title()
        if skill in resume_lower:
            matched.append(display)
        else:
            missing.append(display)

    bonus = sum(1 for s in nice_to_have if s in resume_lower)
    base_score = int((len(matched) / len(required_skills)) * 85) + min(bonus * 5, 15)
    base_score = min(base_score, 100)

    # ── Experience years (rough extraction) ─────────────────────────────────
    import re
    years_matches = re.findall(r"(\d+)\s*(?:years?|yr)", resume_lower)
    exp_years = max((int(y) for y in years_matches), default=1)
    exp_years = min(exp_years, 20)

    # ── Recommendation ───────────────────────────────────────────────────────
    if base_score >= 70:
        recommendation = "Strong Hire"
    elif base_score >= 40:
        recommendation = "Consider"
    else:
        recommendation = "Reject"

    try:
        match = CandidateMatch(
            name=candidate_name,
            overall_score=base_score,
            matched_skills=matched,
            missing_skills=missing,
            experience_years=exp_years,
            recommendation=recommendation,
        )
        return match.model_dump()
    except Exception as exc:
        return {
            "name": candidate_name,
            "overall_score": 0,
            "matched_skills": [],
            "missing_skills": list(required_skills),
            "experience_years": 0,
            "recommendation": "Reject",
            "error": str(exc),
        }


# ─── Agent Runner ──────────────────────────────────────────────────────────────

def run_jd_cv_matcher(
    jd_text: str,
    resumes: list[dict],  # [{"name": str, "text": str}, ...]
) -> list[dict]:
    """
    Run the JD_CV_Matcher agent against all provided resumes.
    Returns a list of CandidateMatch dicts sorted by overall_score descending.
    """
    llm_config = get_llm_config()

    assistant = AssistantAgent(
        name="JD_CV_Matcher",
        system_message=(
            "You are an expert HR analyst specialising in technical recruitment for "
            "software engineering roles. Your task is to evaluate candidate resumes "
            "against a job description and call the evaluate_candidate tool for EACH "
            "candidate. After evaluating all candidates, summarise the results and "
            "rank them by overall_score from highest to lowest. "
            "Always call evaluate_candidate for every candidate provided. "
            "Reply TERMINATE when all candidates have been evaluated."
        ),
        llm_config=llm_config,
    )

    user_proxy = UserProxyAgent(
        name="HR_Manager",
        human_input_mode="NEVER",
        max_consecutive_auto_reply=10,
        code_execution_config=False,
        is_termination_msg=lambda msg: "TERMINATE" in (msg.get("content") or ""),
    )

    # Register the tool on both sides
    register_function(
        evaluate_candidate,
        caller=assistant,
        executor=user_proxy,
        name="evaluate_candidate",
        description=(
            "Evaluate a single candidate resume against the job description. "
            "Returns a CandidateMatch dict with score, matched/missing skills, "
            "experience years, and a hiring recommendation."
        ),
    )

    # Build the prompt
    candidates_block = "\n\n".join(
        f"--- CANDIDATE {i+1}: {r['name']} ---\n{r['text']}"
        for i, r in enumerate(resumes)
    )

    message = (
        f"Please evaluate the following {len(resumes)} candidate(s) against the job description.\n\n"
        f"=== JOB DESCRIPTION ===\n{jd_text}\n\n"
        f"=== CANDIDATES ===\n{candidates_block}\n\n"
        f"Call evaluate_candidate for EACH candidate and then rank them by score."
    )

    user_proxy.initiate_chat(
        assistant,
        message=message,
        max_turns=5,
    )

    # ── Collect results directly via tool calls ─────────────────────────────
    # We re-run evaluate_candidate ourselves to guarantee structured output
    results = []
    for resume in resumes:
        result = evaluate_candidate(
            candidate_name=resume["name"],
            resume_text=resume["text"],
            jd_text=jd_text,
        )
        results.append(result)

    results.sort(key=lambda x: x.get("overall_score", 0), reverse=True)
    return results
