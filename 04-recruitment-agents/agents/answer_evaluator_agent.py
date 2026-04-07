"""
Agent 3: AnswerEvaluatorAgent
Evaluates candidate answers to interview questions and produces per-answer
AnswerEvaluation objects plus an overall_interview_score (0-100).
"""

import os
from autogen import AssistantAgent, UserProxyAgent, register_function

from models.schemas import AnswerEvaluation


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

def evaluate_answer(
    question_id: str,
    question_text: str,
    candidate_answer: str,
    expected_points: list,
) -> dict:
    """
    Evaluate a candidate's answer to one question.
    Returns an AnswerEvaluation as a dict.

    Scoring heuristic:
    - Each expected_point found (case-insensitive keyword match) adds points
    - Minimum score: 1 if answer is non-empty, else 0
    - Maximum score: 10
    """
    answer_lower = candidate_answer.lower().strip()

    if not answer_lower:
        score = 0
        feedback = "No answer was provided."
        improvements = ["Please provide a detailed answer.", "Review the topic thoroughly."]
    else:
        # Keyword coverage heuristic
        points_hit = 0
        for point in expected_points:
            # Check if key keywords from the expected point appear in the answer
            keywords = [w for w in point.lower().split() if len(w) > 3]
            if keywords and any(kw in answer_lower for kw in keywords):
                points_hit += 1

        total_points = max(len(expected_points), 1)
        coverage = points_hit / total_points

        # Base score from coverage (1–10)
        score = max(1, min(10, round(coverage * 10)))

        # Length bonus/penalty
        word_count = len(candidate_answer.split())
        if word_count < 20:
            score = max(1, score - 1)

        # Generate feedback based on score
        if score >= 9:
            feedback = (
                "Excellent answer! You covered the key concepts thoroughly with "
                "clear explanations and practical examples."
            )
        elif score >= 7:
            feedback = (
                "Good answer. You demonstrated solid understanding of the topic. "
                "A few more specific details would make it exceptional."
            )
        elif score >= 5:
            feedback = (
                "Adequate answer. You touched on some important points but missed "
                "several key concepts. More depth and practical examples needed."
            )
        elif score >= 3:
            feedback = (
                "Partial answer. Your response shows basic awareness of the topic "
                "but lacks depth and misses critical concepts."
            )
        else:
            feedback = (
                "Insufficient answer. The response does not adequately address "
                "the question. Significant study in this area is recommended."
            )

        # Identify missing points for improvements
        missed_points = []
        for point in expected_points:
            keywords = [w for w in point.lower().split() if len(w) > 3]
            if keywords and not any(kw in answer_lower for kw in keywords):
                missed_points.append(f"Expand on: {point}")

        improvements = missed_points[:3] if missed_points else [
            "Consider adding concrete code examples",
            "Discuss trade-offs and real-world implications",
        ]

    try:
        evaluation = AnswerEvaluation(
            question_id=question_id,
            question_text=question_text,
            candidate_answer=candidate_answer,
            score=score,
            feedback=feedback,
            improvements=improvements,
        )
        return evaluation.model_dump()
    except Exception as exc:
        return {
            "question_id": question_id,
            "question_text": question_text,
            "candidate_answer": candidate_answer,
            "score": 0,
            "feedback": f"Evaluation error: {exc}",
            "improvements": ["Please re-submit your answer."],
        }


# ─── Agent Runner ──────────────────────────────────────────────────────────────

def run_answer_evaluator(
    questions: list[dict],
    answers: dict[str, str],  # {question_id: candidate_answer}
) -> tuple[list[dict], int]:
    """
    Run the AnswerEvaluator agent for all questions.

    Args:
        questions: List of InterviewQuestion dicts.
        answers: Dict mapping question_id → candidate answer text.

    Returns:
        (evaluations, overall_interview_score)
        - evaluations: list of AnswerEvaluation dicts
        - overall_interview_score: int 0-100 (average score * 10)
    """
    llm_config = get_llm_config()

    assistant = AssistantAgent(
        name="AnswerEvaluator",
        system_message=(
            "You are an expert technical interviewer evaluating candidate responses "
            "to software engineering interview questions. For each question-answer pair, "
            "call the evaluate_answer tool to produce a structured evaluation. "
            "Be fair but rigorous — assess whether the candidate demonstrated real "
            "understanding, not just surface-level knowledge. "
            "Call evaluate_answer for EVERY question provided. "
            "Reply TERMINATE when all evaluations are complete."
        ),
        llm_config=llm_config,
    )

    user_proxy = UserProxyAgent(
        name="Evaluation_Coordinator",
        human_input_mode="NEVER",
        max_consecutive_auto_reply=15,
        code_execution_config=False,
        is_termination_msg=lambda msg: "TERMINATE" in (msg.get("content") or ""),
    )

    register_function(
        evaluate_answer,
        caller=assistant,
        executor=user_proxy,
        name="evaluate_answer",
        description=(
            "Evaluate a candidate's answer to one interview question. "
            "Returns an AnswerEvaluation dict with score (0-10), feedback, "
            "and improvement suggestions."
        ),
    )

    # Build the prompt
    qa_blocks = []
    for q in questions:
        qid = q["question_id"]
        answer = answers.get(qid, "")
        qa_blocks.append(
            f"Question ID: {qid}\n"
            f"Difficulty: {q['difficulty']}\n"
            f"Skill tested: {q['skill_tested']}\n"
            f"Question: {q['question_text']}\n"
            f"Expected points: {', '.join(q.get('expected_points', []))}\n"
            f"Candidate answer: {answer or '[No answer provided]'}"
        )

    message = (
        f"Please evaluate all {len(questions)} candidate answers below.\n"
        f"Call evaluate_answer for each one.\n\n"
        + "\n\n---\n\n".join(qa_blocks)
    )

    user_proxy.initiate_chat(
        assistant,
        message=message,
        max_turns=8,
    )

    # ── Generate evaluations directly for guaranteed schema validity ─────────
    evaluations = []
    for q in questions:
        qid = q["question_id"]
        answer = answers.get(qid, "")
        ev = evaluate_answer(
            question_id=qid,
            question_text=q["question_text"],
            candidate_answer=answer,
            expected_points=q.get("expected_points", []),
        )
        evaluations.append(ev)

    # ── Overall score: average of per-question scores * 10 ──────────────────
    if evaluations:
        avg_score = sum(e["score"] for e in evaluations) / len(evaluations)
        overall_interview_score = min(100, round(avg_score * 10))
    else:
        overall_interview_score = 0

    return evaluations, overall_interview_score
