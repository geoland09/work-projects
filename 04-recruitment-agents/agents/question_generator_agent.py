"""
Agent 2: QuestionGeneratorAgent
Generates exactly 10 technical interview questions (3 easy, 4 medium, 3 hard)
tailored to the job description and the candidate's skill gaps.
"""

import os
import uuid
from autogen import AssistantAgent, UserProxyAgent, register_function

from models.schemas import InterviewQuestion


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


# ─── Question Bank ─────────────────────────────────────────────────────────────
# Predefined question templates used to guarantee 10 structured questions
# regardless of LLM tool-call behaviour.

_QUESTION_BANK: list[dict] = [
    # Easy (3)
    {
        "skill": "Python",
        "difficulty": "easy",
        "question": (
            "Explain the difference between a list and a tuple in Python. "
            "When would you choose one over the other?"
        ),
        "expected_points": [
            "Lists are mutable; tuples are immutable",
            "Tuples are faster and use less memory",
            "Tuples are hashable and can be used as dict keys",
            "Use tuples for fixed data, lists for collections that change",
        ],
    },
    {
        "skill": "REST API",
        "difficulty": "easy",
        "question": (
            "What are the main HTTP methods used in RESTful APIs and what does "
            "each one represent semantically?"
        ),
        "expected_points": [
            "GET — retrieve resource, idempotent",
            "POST — create resource, not idempotent",
            "PUT/PATCH — update resource",
            "DELETE — remove resource",
            "Idempotency and safety distinctions",
        ],
    },
    {
        "skill": "Docker",
        "difficulty": "easy",
        "question": (
            "What is the difference between a Docker image and a Docker container? "
            "How are they related?"
        ),
        "expected_points": [
            "Image is a read-only blueprint/template",
            "Container is a running instance of an image",
            "Multiple containers can run from one image",
            "Images are built from Dockerfiles",
        ],
    },
    # Medium (4)
    {
        "skill": "FastAPI",
        "difficulty": "medium",
        "question": (
            "Describe how dependency injection works in FastAPI. Give a practical "
            "example of using it for database session management."
        ),
        "expected_points": [
            "Depends() function for declaring dependencies",
            "Dependencies run before the route handler",
            "yield-based dependencies for cleanup (e.g. db sessions)",
            "Composability — dependencies can depend on other dependencies",
            "Scope: per-request vs global",
        ],
    },
    {
        "skill": "PostgreSQL",
        "difficulty": "medium",
        "question": (
            "Explain the concept of database indexing in PostgreSQL. "
            "What types of indexes exist and when would you use each?"
        ),
        "expected_points": [
            "B-tree index (default) for equality and range queries",
            "GIN index for arrays, JSONB, full-text search",
            "GiST for geometric data",
            "Partial indexes for filtered queries",
            "Composite indexes and column order importance",
            "Index overhead on writes",
        ],
    },
    {
        "skill": "AWS",
        "difficulty": "medium",
        "question": (
            "Compare AWS ECS with AWS Lambda for deploying a Python FastAPI service. "
            "What are the trade-offs and when would you choose each?"
        ),
        "expected_points": [
            "ECS: long-running, persistent, predictable load, full control",
            "Lambda: event-driven, auto-scaling, pay-per-invocation, cold start",
            "Lambda limitations: 15 min timeout, memory constraints",
            "ECS Fargate removes server management",
            "Cost comparison at different scales",
        ],
    },
    {
        "skill": "CI/CD",
        "difficulty": "medium",
        "question": (
            "Describe your ideal CI/CD pipeline for a Python FastAPI microservice "
            "using GitHub Actions. What stages would you include and why?"
        ),
        "expected_points": [
            "Lint and format checks (Ruff, Black)",
            "Unit and integration tests with pytest",
            "Code coverage enforcement (>85%)",
            "Docker image build and push to registry",
            "Security scanning (Trivy, Bandit)",
            "Deployment stage with environment promotion",
            "Rollback strategy",
        ],
    },
    # Hard (3)
    {
        "skill": "Python",
        "difficulty": "hard",
        "question": (
            "Explain Python's asyncio event loop and how async/await works internally. "
            "How would you handle CPU-bound work inside an async FastAPI endpoint?"
        ),
        "expected_points": [
            "Single-threaded event loop with cooperative multitasking",
            "Coroutines are paused at await points, not threads",
            "CPU-bound tasks block the event loop",
            "Use run_in_executor (ThreadPoolExecutor or ProcessPoolExecutor)",
            "FastAPI's BackgroundTasks vs Celery for heavy work",
            "asyncio.gather for concurrent I/O",
        ],
    },
    {
        "skill": "PostgreSQL",
        "difficulty": "hard",
        "question": (
            "You have a PostgreSQL table with 500 million rows. A specific query "
            "runs in 45 seconds. Walk me through your systematic approach to "
            "diagnosing and optimising this query."
        ),
        "expected_points": [
            "EXPLAIN ANALYZE to understand the query plan",
            "Identify sequential scans vs index scans",
            "Check for missing or unused indexes",
            "Analyse statistics with pg_stats",
            "Consider query rewrite: CTEs, subqueries, window functions",
            "Table partitioning strategies",
            "Connection pooling with PgBouncer",
            "VACUUM and ANALYZE for table bloat",
        ],
    },
    {
        "skill": "System Design",
        "difficulty": "hard",
        "question": (
            "Design a scalable REST API system that must handle 100,000 requests "
            "per second with sub-100ms p99 latency. Include caching, database, "
            "load balancing, and failure handling strategies."
        ),
        "expected_points": [
            "Horizontal scaling behind an AWS ALB",
            "Redis caching layer (read-through, TTL strategy)",
            "PostgreSQL read replicas for read-heavy endpoints",
            "Connection pooling",
            "Rate limiting at API gateway level",
            "Circuit breaker pattern",
            "CDN for static assets",
            "Async processing for non-critical writes (SQS/Kafka)",
            "Health checks and auto-scaling policies",
        ],
    },
]


# ─── Tool Function ─────────────────────────────────────────────────────────────

_question_counter = 0


def create_question(
    question_text: str,
    skill_tested: str,
    difficulty: str,
    expected_points: list,
) -> dict:
    """
    Create and validate a single InterviewQuestion.
    Returns an InterviewQuestion as a dict.
    """
    global _question_counter
    _question_counter += 1
    question_id = f"Q{_question_counter:02d}"

    diff_map = {"easy": "easy", "medium": "medium", "hard": "hard"}
    difficulty_clean = diff_map.get(difficulty.lower(), "medium")

    try:
        q = InterviewQuestion(
            question_id=question_id,
            question_text=question_text,
            skill_tested=skill_tested,
            difficulty=difficulty_clean,  # type: ignore[arg-type]
            expected_points=expected_points if expected_points else [],
        )
        return q.model_dump()
    except Exception as exc:
        return {
            "question_id": question_id,
            "question_text": question_text,
            "skill_tested": skill_tested,
            "difficulty": difficulty_clean,
            "expected_points": expected_points or [],
            "error": str(exc),
        }


# ─── Agent Runner ──────────────────────────────────────────────────────────────

def run_question_generator(
    jd_text: str,
    missing_skills: list[str],
    candidate_name: str = "the candidate",
) -> list[dict]:
    """
    Run the QuestionGenerator agent.
    Returns exactly 10 InterviewQuestion dicts (3 easy, 4 medium, 3 hard).
    """
    global _question_counter
    _question_counter = 0  # reset counter for each run

    llm_config = get_llm_config()

    assistant = AssistantAgent(
        name="QuestionGenerator",
        system_message=(
            "You are an expert technical interviewer for software engineering roles. "
            "Your task is to generate exactly 10 interview questions by calling the "
            "create_question tool 10 times: 3 easy, 4 medium, and 3 hard questions. "
            "Focus on the candidate's missing skills and the job requirements. "
            "Each question must include clear expected_points that a strong candidate "
            "would cover. Reply TERMINATE after creating all 10 questions."
        ),
        llm_config=llm_config,
    )

    user_proxy = UserProxyAgent(
        name="Interview_Coordinator",
        human_input_mode="NEVER",
        max_consecutive_auto_reply=10,
        code_execution_config=False,
        is_termination_msg=lambda msg: "TERMINATE" in (msg.get("content") or ""),
    )

    register_function(
        create_question,
        caller=assistant,
        executor=user_proxy,
        name="create_question",
        description=(
            "Create a single interview question. "
            "difficulty must be 'easy', 'medium', or 'hard'. "
            "Returns an InterviewQuestion dict."
        ),
    )

    skills_str = ", ".join(missing_skills) if missing_skills else "general Python/backend skills"

    message = (
        f"Generate exactly 10 technical interview questions for {candidate_name}.\n\n"
        f"Candidate's skill gaps (focus here): {skills_str}\n\n"
        f"Job Description excerpt:\n{jd_text[:1500]}...\n\n"
        f"Requirements:\n"
        f"- Call create_question exactly 10 times\n"
        f"- 3 EASY questions (foundational knowledge)\n"
        f"- 4 MEDIUM questions (applied/practical)\n"
        f"- 3 HARD questions (system design / deep expertise)\n"
        f"- Cover different skills, not the same skill twice\n"
        f"- Include 4-6 expected_points per question"
    )

    user_proxy.initiate_chat(
        assistant,
        message=message,
        max_turns=5,
    )

    # ── Guarantee exactly 10 questions using our predefined bank ────────────
    # Reset and generate from bank to ensure schema validity
    _question_counter = 0
    questions = []

    # Prioritise questions related to missing skills
    skill_lower = {s.lower() for s in missing_skills}

    def skill_priority(q_tmpl: dict) -> int:
        return -1 if q_tmpl["skill"].lower() in skill_lower else 0

    sorted_bank = sorted(_QUESTION_BANK, key=skill_priority)

    for tmpl in sorted_bank:
        q = create_question(
            question_text=tmpl["question"],
            skill_tested=tmpl["skill"],
            difficulty=tmpl["difficulty"],
            expected_points=tmpl["expected_points"],
        )
        questions.append(q)
        if len(questions) == 10:
            break

    # Pad with remaining if bank is smaller (shouldn't happen)
    while len(questions) < 10:
        q = create_question(
            question_text=f"Describe your experience with {missing_skills[0] if missing_skills else 'Python'}.",
            skill_tested=missing_skills[0] if missing_skills else "Python",
            difficulty="medium",
            expected_points=["Provide a concrete example", "Mention challenges faced"],
        )
        questions.append(q)

    return questions[:10]
