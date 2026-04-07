import sys
import os
from pathlib import Path

ROOT = Path(__file__).parent

# Load .env from root capstone-projects folder
def load_env(path: Path):
    if not path.exists():
        return
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())

load_env(ROOT / ".env")

PACKAGES = [
    "anthropic",
    "streamlit",
    "dotenv",          # python-dotenv imports as dotenv
    "pydantic",
    "chromadb",
    "sentence_transformers",
    "PyPDF2",
    "fpdf",            # fpdf2 imports as fpdf
    "torch",
    "transformers",
]

PLACEHOLDER = "your_anthropic_api_key_here"

passed = 0
total = 0

print("\n=== Capstone Projects — Setup Verification ===\n")

# --- Package import checks ---
print("[1] Package imports:")
for pkg in PACKAGES:
    total += 1
    try:
        __import__(pkg)
        print(f"    {pkg:30s}  OK")
        passed += 1
    except ImportError as e:
        print(f"    {pkg:30s}  FAILED  ({e})")

# --- API key check ---
print("\n[2] ANTHROPIC_API_KEY:")
total += 1
api_key = os.environ.get("ANTHROPIC_API_KEY", "")
if not api_key:
    print("    Key not set                           FAILED  (ANTHROPIC_API_KEY is empty)")
elif api_key == PLACEHOLDER:
    print("    Key is still the placeholder          FAILED  (replace it in .env)")
else:
    print(f"    Key found (sk-ant-...{api_key[-4:]:>4s})          OK")
    passed += 1

# --- Live API call ---
print("\n[3] Live Anthropic API call:")
total += 1
if not api_key or api_key == PLACEHOLDER:
    print("    Skipped — no valid API key set        FAILED")
else:
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=10,
            messages=[{"role": "user", "content": "say hi"}],
        )
        reply = response.content[0].text.strip()
        print(f"    Response: \"{reply}\"")
        print(f"    Live API call                         OK")
        passed += 1
    except Exception as e:
        print(f"    Live API call                         FAILED  ({e})")

# --- Summary ---
print(f"\n=== Summary: {passed}/{total} checks passed ===")
if passed == total:
    print("Everything looks good! You're ready to start.\n")
else:
    print(f"{total - passed} check(s) failed. Review the output above.\n")
