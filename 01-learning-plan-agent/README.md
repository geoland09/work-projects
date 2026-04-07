# Learning Plan Agent

A multi-agent system that creates a personalised week-by-week learning plan from a
learner profile, using Claude via the Anthropic SDK with `tool_use` (function calling).

## How It Works

Three agents run in sequence:

1. **CourseAgent** — searches the course catalogue and recommends courses matching the learner's goal
2. **PrereqResolverAgent** — resolves the full prerequisite chain using topological sort
3. **PlanGeneratorAgent** — schedules courses into a week-by-week Markdown plan

## Prerequisites

- Python 3.10+
- An Anthropic API key set in `capstone-projects/.env`

---

## Running the Project (Windows)

### Option A — Web UI (recommended, no commands needed)

Double-click `run.bat` inside `01-learning-plan-agent/`.

The browser opens automatically at **http://localhost:8501**. From there:
1. Fill in your name, grade, skill level, and learning goal
2. Select any courses you have already completed
3. Click **Generate Learning Plan**
4. Download the result as **PDF** or **Markdown**

### Option B — Command line

Open a terminal in `capstone-projects/`, activate the virtual environment, then run:

```bat
.venv\Scripts\activate
cd 01-learning-plan-agent
python main.py
```

This runs all 3 agents and prints the plan to the terminal.

**Output is saved to:**
- `output/learning_plan.md` — always overwritten with the latest plan
- `output/learning_plan.pdf` — PDF version, also overwritten
- `output/learning_plan_alex_chen_20260406_....md/.pdf` — timestamped copies kept for every run

### Option C — Custom learner profile

```bat
python main.py --profile path/to/your_profile.json
```

---

## File Overview

| File | Purpose |
|---|---|
| `run.bat` | Double-click launcher for the web UI |
| `main.py` | CLI runner — full pipeline end-to-end |
| `app.py` | Streamlit web UI |
| `agents/course_fetcher_agent.py` | Agent 1: recommends courses |
| `agents/prereq_resolver_agent.py` | Agent 2: resolves prerequisite chain |
| `agents/plan_generator_agent.py` | Agent 3: generates the Markdown plan |
| `tools/lms_tools.py` | Tool implementations (no API calls) |
| `utils/pdf_export.py` | Converts Markdown plan to PDF |
| `data/courses.json` | Catalogue of 17 mock courses |
| `data/sample_learner_profile.json` | Example profile (Alex Chen) |
| `output/learning_plan.md` | Latest generated plan (Markdown) |
| `output/learning_plan.pdf` | Latest generated plan (PDF) |
| `CLAUDE.md` | Full architectural documentation |

## Learner Profile Format

```json
{
  "name": "Alex Chen",
  "current_grade": "B",
  "completed_courses": ["py101", "web101"],
  "skill_level": "beginner",
  "learning_goal": "Become a machine learning engineer"
}
```
