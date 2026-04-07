# Capstone Projects

Five Python capstone projects built with the Anthropic SDK and related tools.

## Projects

| Folder | Project |
|--------|---------|
| `01-learning-plan-agent/` | Learning Plan Agent |
| `02-delivery-audit-agent/` | Delivery Audit Agent |
| `03-agentic-rag/` | Agentic RAG |
| `04-recruitment-agents/` | Recruitment Agents |
| `05-project-creation-agent/` | Project Creation Agent |

## Prerequisites

- **Python 3.10 or higher** — check with `python --version`
- **An Anthropic API key** — get one at https://console.anthropic.com

## One-time Setup

### 1. Run the setup script

```bash
python setup.py
```

This will:
- Verify your Python version
- Create a shared virtual environment at `.venv/`
- Install all required packages
- Copy `.env.example` into each project folder

### 2. Add your API key

Edit `.env` in the root `capstone-projects/` folder and replace the placeholder:

```
ANTHROPIC_API_KEY=your_anthropic_api_key_here
```

with your real key:

```
ANTHROPIC_API_KEY=sk-ant-...
```

### 3. Activate the virtual environment

**Mac / Linux:**
```bash
source .venv/bin/activate
```

**Windows (Command Prompt):**
```bat
.venv\Scripts\activate
```

**Windows (PowerShell):**
```powershell
.venv\Scripts\Activate.ps1
```

### 4. Verify setup

```bash
python verify_setup.py
```

This checks all imports and makes a live API call to confirm your key is valid.

## Running the Projects

With the venv active, navigate into a project folder and follow its own instructions:

```bash
cd 01-learning-plan-agent
# e.g.: streamlit run app.py
# e.g.: python main.py
```

Each project may include its own README with more specific instructions.

## Shared Dependencies

All packages are installed into a single shared `.venv/`:

- `anthropic` — Anthropic SDK
- `streamlit` — web UI framework
- `python-dotenv` — load `.env` files
- `pydantic` — data validation
- `chromadb` — vector database
- `sentence-transformers` — text embeddings
- `PyPDF2` — PDF reading
- `fpdf2` — PDF generation
- `torch` — deep learning framework
- `transformers` — Hugging Face model hub
