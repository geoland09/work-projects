# Delivery Audit Agent — CLAUDE.md

## Project Overview
Multi-agent system that audits project delivery documents (SoW, Project Plan, Risk Register) using the Anthropic API with tool_use. Each reviewer agent validates a checklist in parallel via ThreadPoolExecutor, and an orchestrator collects results for a final audit score.

## Architecture
- **OrchestratorAgent**: Spawns 3 reviewer agents in parallel (ThreadPoolExecutor, max_workers=3), collects results, then invokes ChecklistValidatorAgent.
- **SoWReviewerAgent**: Validates Statement of Work against 8-item checklist using tool_use.
- **ProjectPlanReviewerAgent**: Validates project plan against 8-item checklist using tool_use.
- **RiskRegisterReviewerAgent**: Validates risk register against 6-item checklist using tool_use.
- **ChecklistValidatorAgent**: Aggregates all results, computes 0–100 score, identifies critical failures, produces executive summary.

## Model
Uses `claude-haiku-4-5-20251001` for all agents (fast and cost-efficient).

## Key Files
- `agents/orchestrator_agent.py` — parallel orchestration logic
- `agents/sow_reviewer_agent.py` — SoW validation
- `agents/project_plan_reviewer_agent.py` — project plan validation
- `agents/risk_register_reviewer_agent.py` — risk register validation
- `agents/checklist_validator_agent.py` — final scoring and summary
- `data/audit_checklist.json` — all checklist definitions
- `data/sample_*.txt` — realistic mock documents with intentional gaps
- `app.py` — Streamlit UI
- `main.py` — CLI entry point

## Running
```bash
pip install -r requirements.txt
cp .env.example .env  # fill in API key
streamlit run app.py  # web UI
python main.py        # CLI mode using sample files
```

## Tool Use Pattern
Each reviewer agent defines a `validate_item` tool:
```json
{
  "name": "validate_item",
  "input_schema": {
    "item_name": "string",
    "status": "pass | fail | partial",
    "notes": "string"
  }
}
```
The agent calls this tool once per checklist item. Results are accumulated and returned as a structured dict.

## Scoring
- pass = 1.0, partial = 0.5, fail = 0.0
- Overall score = (total points / max points) * 100
- Green ≥ 80, Yellow 60–79, Red < 60
