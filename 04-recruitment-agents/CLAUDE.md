# CLAUDE.md — Recruitment Agents Project

## Project Overview
This is a multi-agent AI recruitment pipeline built with AutoGen and Claude.
It automates four stages of technical hiring: CV matching, interview question
generation, answer evaluation, and personalised learning plan creation.

## Architecture

### Agents (agents/)
Each agent follows the same pattern:
- An `AssistantAgent` with a domain-specific system prompt
- A `UserProxyAgent` with `human_input_mode="NEVER"`
- One registered tool function that validates via Pydantic and returns a dict
- A `run_*()` function that orchestrates the chat and returns structured results

The agents use both AutoGen's LLM-driven tool calls AND a direct invocation
of the tool at the end to guarantee schema-valid output regardless of LLM
formatting. This dual-path approach makes the pipeline robust.

### Data Models (models/schemas.py)
Pydantic v2 models:
- `CandidateMatch` — CV evaluation result (score 0-100)
- `InterviewQuestion` — single question with difficulty and expected points
- `AnswerEvaluation` — per-answer score (0-10) + feedback
- `LearningPlan` — week-by-week learning schedule

### LLM Config
All agents use:
```python
llm_config = {
    "config_list": [{
        "model": "claude-3-5-sonnet-20241022",
        "api_key": os.environ["ANTHROPIC_API_KEY"],
        "api_type": "anthropic",
    }],
    "temperature": 0.2,
}
```

## Running the Project

### Prerequisites
```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

### Streamlit App (recommended)
```bash
streamlit run app.py
```
Navigate to http://localhost:8501

### CLI (end-to-end test)
```bash
python main.py                # uses default sample data, interviews top candidate
python main.py --candidate 1  # interviews second-ranked candidate
```

## Data Files
- `data/job_description.txt` — Senior Python Developer JD (TechNova Solutions)
- `data/resume_1.txt` — Strong match (~90%): Alexandra Ionescu, 7yr Python+FastAPI+AWS
- `data/resume_2.txt` — Partial match (~55%): Mihai Popescu, 3yr Python+Django, no AWS
- `data/resume_3.txt` — Weak match (~25%): Andrei Stan, 1yr Python, junior level
- `data/learning_resources.json` — 20 curated resources across 7 skills

## Key Design Decisions
- **No LangChain** — pure AutoGen + Anthropic SDK
- **Pydantic v2** for all data validation (field_validator, model_dump())
- **Dual-path tool execution**: AutoGen drives the conversation; we also call
  the tool directly at the end to guarantee valid output
- **human_input_mode="NEVER"** on all UserProxyAgents — fully automated
- **max_turns** set on every `initiate_chat` call to prevent infinite loops
- **Heuristic scoring** in tools so they produce meaningful results without
  needing another LLM call inside the tool

## Testing Individual Agents
```python
# From project root
import os; os.environ["ANTHROPIC_API_KEY"] = "your-key"

from agents.jd_cv_matcher_agent import run_jd_cv_matcher
results = run_jd_cv_matcher(jd_text="...", resumes=[{"name": "Test", "text": "..."}])
print(results)
```

## Output
Reports are saved to `output/report.txt` after a full pipeline run.
