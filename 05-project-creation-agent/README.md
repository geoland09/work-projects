# Project Creation Agent

An AutoGen multi-agent pipeline that reads a Statement of Work (SoW) PDF and
automatically creates a structured project record in the mock **Accelerate**
project management system.

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set your API key
```bash
cp .env.example .env
# Open .env and set ANTHROPIC_API_KEY=sk-ant-...
```

### 3. Generate sample data ← **Run this first!**
```bash
python generate_sample_data.py
```
This creates `data/sample_sow.pdf` — a 2-page Statement of Work for
*Acme Corp / Digital Transformation & Cloud Migration Programme*.

> **Windows shortcut:** double-click `generate_sample_data.bat` in Explorer — no terminal needed.

### 4. Launch the Streamlit wizard
```bash
streamlit run app.py
```

> **Windows shortcut:** double-click `run_app.bat` in Explorer — no terminal needed.

### (Optional) Headless CLI test
```bash
python main.py data/sample_sow.pdf
```

---

## Pipeline

```
PDF Upload
    │
    ▼
Agent 1 — SoWParser          (AutoGen + Claude Haiku)
    Extract: client, dates, budget, deliverables, team, tech…
    │
    ▼
Agent 2 — MasterDataEnricher (AutoGen + Claude Haiku)
    Enrich: client_id, account_manager, delivery_framework, team_composition
    │
    ▼
Agent 3 — ProjectDrafter     (AutoGen + Claude Haiku)
    Validate against Accelerate schema → create draft
    │
    ▼
ReviewOrchestrator           (plain Python)
    User reviews/edits → submit to Accelerate mock API
```

## Project Structure

```
05-project-creation-agent/
├── README.md
├── requirements.txt
├── .env.example
├── CLAUDE.md
├── main.py                      # CLI entry point
├── generate_sample_data.py      # Creates data/sample_sow.pdf
├── generate_sample_data.bat     # Windows double-click shortcut
├── app.py                       # Streamlit wizard
├── run_app.bat                  # Windows double-click shortcut
├── agents/
│   ├── sow_parser_agent.py
│   ├── master_data_agent.py
│   ├── project_draft_agent.py
│   └── review_orchestrator.py
├── data/
│   ├── master_data.json
│   ├── accelerate_schema.json
│   └── sample_sow.pdf           # generated
├── models/
│   └── schemas.py
├── tools/
│   ├── pdf_reader.py
│   └── accelerate_api_mock.py
└── output/
    └── submission_summary.txt   # generated after submission
```

## Framework & Model

| Item | Value |
|---|---|
| Framework | AutoGen (`pyautogen`) |
| Model | `claude-sonnet-4-6` via Anthropic API |
| UI | Streamlit |
| Schemas | Pydantic v2 |
| PDF read | PyPDF2 |
| PDF generate | fpdf2 |
