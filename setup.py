import sys
import os
import subprocess
import shutil
from pathlib import Path

ROOT = Path(__file__).parent
VENV_DIR = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements-all.txt"
ENV_EXAMPLE = ROOT / ".env.example"

PROJECT_DIRS = [
    "01-learning-plan-agent",
    "02-delivery-audit-agent",
    "03-agentic-rag",
    "04-recruitment-agents",
    "05-project-creation-agent",
]

def check_python_version():
    major, minor = sys.version_info[:2]
    if (major, minor) < (3, 10):
        print(f"ERROR: Python 3.10+ required. You have {major}.{minor}.")
        sys.exit(1)
    print(f"  Python {major}.{minor} — OK")

def create_venv():
    if VENV_DIR.exists():
        print(f"  Virtual environment already exists at {VENV_DIR} — skipping creation.")
    else:
        print(f"  Creating virtual environment at {VENV_DIR} ...")
        subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], check=True)
        print("  Virtual environment created.")

def get_venv_python():
    if sys.platform == "win32":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"

def install_packages():
    venv_python = get_venv_python()
    print(f"  Installing packages from {REQUIREMENTS} ...")
    subprocess.run(
        [str(venv_python), "-m", "pip", "install", "--upgrade", "pip"],
        check=True,
    )
    subprocess.run(
        [str(venv_python), "-m", "pip", "install", "-r", str(REQUIREMENTS)],
        check=True,
    )
    print("  All packages installed.")

def copy_env_files():
    if not ENV_EXAMPLE.exists():
        print(f"  WARNING: {ENV_EXAMPLE} not found — skipping .env copy.")
        return
    for name in PROJECT_DIRS:
        project_env = ROOT / name / ".env"
        if project_env.exists():
            print(f"  {name}/.env already exists — skipping.")
        else:
            shutil.copy(ENV_EXAMPLE, project_env)
            print(f"  Copied .env.example -> {name}/.env")

def main():
    print("\n=== Capstone Projects Setup ===\n")

    print("[1/4] Checking Python version...")
    check_python_version()

    print("\n[2/4] Creating virtual environment...")
    create_venv()

    print("\n[3/4] Installing packages...")
    install_packages()

    print("\n[4/4] Copying .env files to project folders...")
    copy_env_files()

    print("\n=== Setup complete! ===")
    print("\nNext steps:")
    print("  1. Edit capstone-projects/.env and set your ANTHROPIC_API_KEY")
    if sys.platform == "win32":
        print("  2. Activate venv: capstone-projects\\.venv\\Scripts\\activate")
    else:
        print("  2. Activate venv: source capstone-projects/.venv/bin/activate")
    print("  3. Run verify_setup.py to confirm everything works")

if __name__ == "__main__":
    main()
