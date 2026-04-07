# CLAUDE.md — Learning Plan Agent

## Project Overview

This project implements a multi-agent learning plan generator using the Anthropic SDK
with `tool_use` (function calling). Three specialised agents run sequentially to
produce a personalised week-by-week study plan from a learner profile.

## Folder Structure

```
01-learning-plan-agent/
├── main.py                          # CLI entry point — runs the full pipeline
├── app.py                           # Streamlit web UI
├── requirements.txt                 # Project dependencies
├── .env.example                     # API key template
├── CLAUDE.md                        # This file
│
├── agents/                          # One file per agent
│   ├── __init__.py
│   ├── course_fetcher_agent.py      # Step 1: recommends courses
│   ├── prereq_resolver_agent.py     # Step 2: resolves dependency order
│   └── plan_generator_agent.py      # Step 3: writes the Markdown plan
│
├── tools/                           # Pure Python tool implementations
│   ├── __init__.py
│   └── lms_tools.py                 # All LMS tool functions (no API calls)
│
├── data/                            # Static data files
│   ├── courses.json                 # 17 mock courses with prereqs
│   └── sample_learner_profile.json  # Example learner (Alex Chen)
│
└── output/                          # Generated plans are saved here
    └── learning_plan.md             # Latest generated plan (stable path)
```

## Agent Architecture

Each agent follows the same pattern:

1. **System prompt** — defines the agent's role, strategy, and output format.
2. **Tools list** — JSON schema definitions of the tools the agent can call.
3. **Agent loop** — sends messages → checks `stop_reason`:
   - `"tool_use"` → execute the tool, append results, loop again
   - `"end_turn"` → extract and return the final text
4. **Result parsing** — extracts JSON or Markdown from the final response.

### Agent Pipeline

```
Learner Profile
      │
      ▼
CourseAgent (course_fetcher_agent.py)
  Tools: search_courses, get_course_details
  Output: list of recommended course IDs
      │
      ▼
PrereqResolverAgent (prereq_resolver_agent.py)
  Tools: get_prerequisites, resolve_prereq_chain, get_course_details
  Output: ordered_course_ids (topological sort) + explanation
      │
      ▼
PlanGeneratorAgent (plan_generator_agent.py)
  Tools: create_weekly_plan, get_course_details
  Output: Markdown learning plan string
      │
      ▼
output/learning_plan.md  +  console output  +  Streamlit UI
```

## Tools (tools/lms_tools.py)

| Function | Description |
|---|---|
| `load_courses()` | Load all courses from `data/courses.json` |
| `search_courses(query, level, category, exclude_ids)` | Filter courses |
| `get_course_details(course_id)` | Single course lookup |
| `get_prerequisites(course_id)` | Direct prerequisites for a course |
| `resolve_prereq_chain(course_ids)` | Full topological sort (DFS) |
| `create_weekly_plan(course_ids, hours_per_week, start_date)` | Schedule into weeks |

## Key Design Decisions

- **No LangChain / AutoGen** — agents are implemented directly with `anthropic.Anthropic().messages.create()`.
- **tool_use loop** — each agent has a `_agent_loop()` function with a 15-iteration safety cap.
- **Separation of concerns** — tool implementations live in `tools/lms_tools.py` (pure Python, no API calls). Agents only define tool schemas and call these functions.
- **Dual .env loading** — `main.py` and `app.py` load `.env` from both the project folder and the parent `capstone-projects/` folder, so a single shared API key works.
- **Grade-based pacing** — `PlanGeneratorAgent` adjusts hours/week by grade (A→15h, B→10h, C→8h, D→6h).

## Running the Project

```bash
# CLI — full pipeline
python main.py

# CLI — custom profile
python main.py --profile path/to/profile.json

# Streamlit UI
streamlit run app.py
```

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | Yes | Your Anthropic API key (`sk-ant-...`) |
