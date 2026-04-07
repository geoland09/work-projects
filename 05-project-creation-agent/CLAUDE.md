# CLAUDE.md — Project Creation Agent

## Project Overview
AutoGen multi-agent pipeline that reads a Statement of Work PDF and creates a
structured project record in the mock Accelerate system.

## Architecture

| Component | Role |
|---|---|
| `agents/sow_parser_agent.py` | Agent 1 — extracts SoW fields from PDF text |
| `agents/master_data_agent.py` | Agent 2 — enriches with client/framework/team data |
| `agents/project_draft_agent.py` | Agent 3 — validates and creates draft |
| `agents/review_orchestrator.py` | Plain Python orchestrator (no LLM) |
| `app.py` | Streamlit 4-step wizard UI |
| `main.py` | CLI entry point for headless testing |

## Model
All agents use `claude-sonnet-4-6` via Anthropic API with `temperature: 0.1`.

## Setup
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set your API key
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY

# 3. Generate sample data
python generate_sample_data.py

# 4. Run the Streamlit app
streamlit run app.py

# Or run headless CLI
python main.py data/sample_sow.pdf
```

## Key Conventions
- All AutoGen `UserProxyAgent` instances use `human_input_mode="NEVER"`
- Every `initiate_chat` call has `max_turns` set
- All Pydantic validation is wrapped in `try/except` — never crash
- Agents have fallback logic (direct extraction) if AutoGen tool calls don't fire
- `tools/accelerate_api_mock.py` uses an in-memory dict; state resets per process

## Session State Keys (Streamlit)
| Key | Type | Description |
|---|---|---|
| `extracted_data` | `ExtractedSoWData` | Output of Agent 1 |
| `enriched_data` | `EnrichedProjectData` | Output of Agent 2 |
| `draft_project` | `AccelerateProject` | Output of Agent 3 |
| `validation_errors` | `list[str]` | Errors from draft validation |
| `project_id` | `str` | Mock Accelerate project ID |
| `submission_result` | `SubmissionResult` | Final submission response |
