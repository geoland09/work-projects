# Delivery Audit Agent

A multi-agent AI system that audits project delivery documents — Statement of Work, Project Plan,
and Risk Register — against best-practice checklists using the Anthropic API with `tool_use`.

---

## Requirements

| Requirement | Version |
|-------------|---------|
| Python | 3.10 or newer |
| anthropic | >= 0.40.0 |
| streamlit | >= 1.35.0 |
| python-dotenv | >= 1.0.0 |
| PyPDF2 | >= 3.0.0 |

Install all dependencies with one command:

```bash
pip install -r requirements.txt
```

You also need an **Anthropic API key**. The key is stored in the `.env` file in this folder:

```
ANTHROPIC_API_KEY=sk-ant-api03-...
```

---

## How to Run

### Option 1 — Double-click (easiest, no terminal needed)

Two launcher scripts are included in this folder:

| File | What it does |
|------|--------------|
| `launch_app.bat` | Opens the Streamlit web UI in your browser |
| `install_and_launch.bat` | Installs dependencies first, then opens the web UI |

**First time?** Double-click `install_and_launch.bat`.  
**After that?** Double-click `launch_app.bat`.

> A terminal window will open briefly, then your browser will open automatically at `http://localhost:8501`.

---

### Option 2 — Terminal (Streamlit web UI)

```bash
cd "capstone-projects/02-delivery-audit-agent"
streamlit run app.py
```

Then open your browser at `http://localhost:8501`.

---

### Option 3 — Terminal (CLI mode, uses sample files)

```bash
cd "capstone-projects/02-delivery-audit-agent"
python main.py
```

Prints a full audit report in the terminal using the sample documents in `data/`.

---

## How the App Works

1. Open the web UI (`launch_app.bat` or `streamlit run app.py`)
2. Upload your documents (SoW, Project Plan, Risk Register) — `.txt` or `.pdf` accepted
   - Or leave the **"Use sample..."** checkboxes ticked to test with the included mock documents
3. Click **Run Audit**
4. Results appear in three columns — one per document — with green / yellow / red status per item
5. The bottom section shows the **Overall Score**, **Critical Failures list**, and an **Executive Summary**

---

## Architecture

```
OrchestratorAgent
├── SoWReviewerAgent          ──┐
├── ProjectPlanReviewerAgent  ──┼── run in PARALLEL (ThreadPoolExecutor, max_workers=3)
├── RiskRegisterReviewerAgent ──┘
└── ChecklistValidatorAgent      ── aggregates results, computes score, writes executive summary
```

Each reviewer agent uses Claude's `tool_use` feature — it calls `validate_item(item_name, status, notes)`
once per checklist item, producing a structured pass / fail / partial result.

---

## Scoring

| Score | Colour | Meaning |
|-------|--------|---------|
| 80 – 100 | Green | Good — ready for delivery |
| 60 – 79 | Yellow | Needs attention — gaps to close before delivery |
| 0 – 59 | Red | Critical — significant issues must be resolved |

- `pass` = 1.0 point, `partial` = 0.5 points, `fail` = 0.0 points
- Per-document score = (total points / max points) x 100
- Overall score = average of the three document scores

---

## Checklists

**Statement of Work (8 items)**
- Project scope defined
- Deliverables listed
- Acceptance criteria present
- Timeline included
- Budget mentioned
- Stakeholders identified
- Assumptions listed
- Exclusions stated

**Project Plan (8 items)**
- WBS present
- Milestones defined
- Dependencies mapped
- Resource allocation
- Critical path identified
- Risk buffer included
- Baseline set
- Approval sign-off

**Risk Register (6 items)**
- Risk ID present
- Impact rating
- Probability rating
- Mitigation plan
- Risk owner assigned
- Residual risk assessed

---

## Sample Documents

The `data/` folder contains realistic mock documents that intentionally omit some items so the
audit produces real findings out of the box:

| File | Intentional gaps |
|------|-----------------|
| `sample_sow.txt` | Missing budget section and acceptance criteria |
| `sample_project_plan.txt` | Missing critical path, risk buffer, baseline, and approval sign-off |
| `sample_risk_register.txt` | Missing risk owners and residual risk assessments for some entries |

---

## File Structure

```
02-delivery-audit-agent/
├── launch_app.bat              <- double-click to open web UI
├── install_and_launch.bat      <- double-click to install deps + open web UI
├── app.py                      <- Streamlit web UI
├── main.py                     <- CLI entry point
├── requirements.txt
├── .env                        <- your API key goes here
├── .env.example
├── CLAUDE.md
├── agents/
│   ├── orchestrator_agent.py
│   ├── sow_reviewer_agent.py
│   ├── project_plan_reviewer_agent.py
│   ├── risk_register_reviewer_agent.py
│   └── checklist_validator_agent.py
└── data/
    ├── audit_checklist.json
    ├── sample_sow.txt
    ├── sample_project_plan.txt
    └── sample_risk_register.txt
```
