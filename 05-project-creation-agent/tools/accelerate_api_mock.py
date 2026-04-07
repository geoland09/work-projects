import random
from datetime import datetime

_projects: dict = {}


def create_project(data: dict) -> dict:
    """Create a draft project in the mock Accelerate system."""
    project_id = f"PROJ-{random.randint(1000, 9999)}"
    draft_url = f"https://accelerate.mock/projects/{project_id}"
    _projects[project_id] = {**data, "status": "draft", "project_id": project_id}
    return {
        "status": "draft",
        "project_id": project_id,
        "draft_url": draft_url,
    }


def submit_project(project_id: str, data: dict) -> dict:
    """Submit a project for approval in the mock Accelerate system."""
    _projects[project_id] = {**data, "status": "submitted", "project_id": project_id}
    return {
        "status": "submitted",
        "project_id": project_id,
        "created_at": datetime.now().isoformat(),
        "accelerate_url": f"https://accelerate.mock/projects/{project_id}",
    }


def get_project(project_id: str) -> dict | None:
    """Retrieve a stored project by ID."""
    return _projects.get(project_id)
