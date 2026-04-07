# Recruitment Agents

A fully automated AI-powered technical recruitment pipeline built with **AutoGen** and **Claude Haiku** (`claude-haiku-4-5-20251001`). Four specialised agents handle every stage of the hiring process — from CV screening to personalised learning plans.

## What It Does

| Step | Agent | Input | Output |
|------|-------|-------|--------|
| 1 | **JD_CV_Matcher** | Job description + resumes | Ranked candidates with match scores |
| 2 | **QuestionGenerator** | JD + candidate skill gaps | 10 tailored interview questions |
| 3 | **AnswerEvaluator** | Questions + candidate answers | Per-answer scores + overall score |
| 4 | **SkillGapPlanner** | Candidate skill gaps | Week-by-week learning plan |

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set your API key
```bash
cp .env.example .env
# Edit .env — add your ANTHROPIC_API_KEY
```

### 3. Run the Streamlit app
```bash
streamlit run app.py
```

Or run the full CLI pipeline:
```bash
python main.py
```

## Project Structure

```
04-recruitment-agents/
├── app.py                          # Streamlit 4-step wizard
├── main.py                         # CLI end-to-end runner
├── requirements.txt
├── .env.example
├── CLAUDE.md                       # Architecture & dev guide
├── agents/
│   ├── __init__.py
│   ├── jd_cv_matcher_agent.py      # Agent 1 — resume vs JD scoring
│   ├── question_generator_agent.py # Agent 2 — 10 interview questions
│   ├── answer_evaluator_agent.py   # Agent 3 — answer scoring
│   └── skill_gap_planner_agent.py  # Agent 4 — learning plan
├── models/
│   ├── __init__.py
│   └── schemas.py                  # Pydantic v2 data models
├── data/
│   ├── job_description.txt         # Senior Python Developer JD
│   ├── resume_1.txt                # Strong match (~90%)
│   ├── resume_2.txt                # Partial match (~55%)
│   ├── resume_3.txt                # Weak match (~25%)
│   └── learning_resources.json     # 20 curated learning resources
└── output/
    └── report.txt                  # Generated after pipeline run
```

## Tech Stack

- **[AutoGen](https://github.com/microsoft/autogen)** — multi-agent orchestration
- **[Anthropic Claude](https://www.anthropic.com/)** — `claude-3-5-sonnet-20241022`
- **[Streamlit](https://streamlit.io/)** — interactive web UI
- **[Pydantic v2](https://docs.pydantic.dev/latest/)** — data validation
- **[python-dotenv](https://pypi.org/project/python-dotenv/)** — env management

## Sample Data

The project ships with realistic sample data:

- **Job Description**: Senior Python Developer at TechNova Solutions (FastAPI, PostgreSQL, Docker, AWS, CI/CD required)
- **Resume 1** — Alexandra Ionescu: 7yr Python, FastAPI, AWS, Docker → ~90% match
- **Resume 2** — Mihai Popescu: 3yr Python, Django (not FastAPI), Docker, no AWS → ~55% match
- **Resume 3** — Andrei Stan: 1yr Python, Flask basics, junior level → ~25% match

## Streamlit App — 4-Step Wizard

**Step 1 — Match Candidates**
- Upload a JD and up to 3 resumes (or use defaults)
- Click "Match Candidates" → Agent 1 runs
- See ranked results table with colour-coded scores (green/yellow/red)
- Select a candidate to interview

**Step 2 — Interview Questions**
- Click "Generate Questions" → Agent 2 runs
- Browse questions in Easy / Medium / Hard tabs
- Type answers in text areas
- Submit when all 10 are answered

**Step 3 — Evaluation Results**
- Click "Evaluate Answers" → Agent 3 runs
- See per-question score (0-10) with progress bars and feedback
- Overall interview score displayed as a large metric

**Step 4 — Learning Plan**
- Click "Generate Plan" → Agent 4 runs
- Browse resources grouped by skill in expandable sections
- View week-by-week schedule as a table
- Download full report as `report.txt`

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `ANTHROPIC_API_KEY` | Yes | Your Anthropic API key from console.anthropic.com |

## License

MIT
