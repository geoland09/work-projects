"""
LMS tool implementations used by the agents via tool_use.
All functions return plain Python objects (dicts/lists) that are
JSON-serialisable so they can be passed back as tool results.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

_DATA_DIR = Path(__file__).parent.parent / "data"
_COURSES_FILE = _DATA_DIR / "courses.json"

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load_raw_courses() -> list[dict]:
    with open(_COURSES_FILE, encoding="utf-8") as f:
        return json.load(f)


def _course_map() -> dict[str, dict]:
    return {c["id"]: c for c in _load_raw_courses()}


# ---------------------------------------------------------------------------
# Public tool functions
# ---------------------------------------------------------------------------

def load_courses() -> list[dict]:
    """Return all courses from the catalogue."""
    return _load_raw_courses()


def search_courses(
    query: str | None = None,
    level: str | None = None,
    category: str | None = None,
    exclude_ids: list[str] | None = None,
) -> list[dict]:
    """
    Search and filter the course catalogue.

    Args:
        query: Free-text search against title and description.
        level: One of 'beginner', 'intermediate', 'advanced'.
        category: Exact category match (case-insensitive).
        exclude_ids: Course IDs to exclude from results.

    Returns:
        List of matching course objects.
    """
    courses = _load_raw_courses()
    exclude = set(exclude_ids or [])

    results = []
    for course in courses:
        if course["id"] in exclude:
            continue
        if level and course["level"] != level:
            continue
        if category and course["category"].lower() != category.lower():
            continue
        if query:
            q = query.lower()
            if q not in course["title"].lower() and q not in course["description"].lower():
                continue
        results.append(course)

    return results


def get_course_details(course_id: str) -> dict[str, Any]:
    """
    Return full details for a single course.

    Args:
        course_id: The course identifier (e.g. 'py101').

    Returns:
        Course dict, or {'error': '...'} if not found.
    """
    cm = _course_map()
    if course_id not in cm:
        return {"error": f"Course '{course_id}' not found."}
    return cm[course_id]


def get_prerequisites(course_id: str) -> dict[str, Any]:
    """
    Return the direct prerequisites for a course.

    Args:
        course_id: The course identifier.

    Returns:
        Dict with 'course_id', 'prerequisites' (list of course dicts),
        or {'error': '...'} if not found.
    """
    cm = _course_map()
    if course_id not in cm:
        return {"error": f"Course '{course_id}' not found."}
    course = cm[course_id]
    prereq_details = [cm[pid] for pid in course["prerequisites"] if pid in cm]
    return {
        "course_id": course_id,
        "course_title": course["title"],
        "prerequisites": prereq_details,
    }


def resolve_prereq_chain(course_ids: list[str]) -> dict[str, Any]:
    """
    Resolve the full prerequisite chain for a list of target courses
    using a depth-first topological sort.

    Args:
        course_ids: List of target course IDs.

    Returns:
        Dict with 'ordered_courses': list of course objects in dependency order
        (prerequisites first), with duplicates removed.
    """
    cm = _course_map()
    visited: set[str] = set()
    order: list[str] = []

    def dfs(cid: str) -> None:
        if cid in visited:
            return
        visited.add(cid)
        course = cm.get(cid)
        if course is None:
            return
        for prereq_id in course.get("prerequisites", []):
            dfs(prereq_id)
        order.append(cid)

    for cid in course_ids:
        dfs(cid)

    ordered = [cm[cid] for cid in order if cid in cm]
    return {"ordered_courses": ordered, "total_count": len(ordered)}


def create_weekly_plan(
    course_ids: list[str],
    hours_per_week: int = 10,
    start_date: str | None = None,
) -> dict[str, Any]:
    """
    Generate a week-by-week learning plan for an ordered list of courses.

    Args:
        course_ids: Ordered list of course IDs (prerequisites first).
        hours_per_week: Study hours the learner can commit per week.
        start_date: ISO date string (YYYY-MM-DD) for plan start; defaults to today.

    Returns:
        Dict with 'weeks': list of week objects, 'total_weeks': int,
        'total_hours': int, 'estimated_completion': str.
    """
    cm = _course_map()
    if start_date:
        current_date = date.fromisoformat(start_date)
    else:
        current_date = date.today()

    weeks: list[dict] = []
    week_num = 1
    hours_remaining_this_week = hours_per_week
    current_week: dict = {"week": week_num, "start_date": current_date.isoformat(), "courses": [], "hours": 0}

    for cid in course_ids:
        course = cm.get(cid)
        if not course:
            continue
        hours_left = course["duration_hours"]
        while hours_left > 0:
            chunk = min(hours_left, hours_remaining_this_week)
            # Add to current week
            existing = next((c for c in current_week["courses"] if c["id"] == cid), None)
            if existing:
                existing["hours_this_week"] += chunk
            else:
                current_week["courses"].append({
                    "id": cid,
                    "title": course["title"],
                    "level": course["level"],
                    "category": course["category"],
                    "hours_this_week": chunk,
                    "total_duration_hours": course["duration_hours"],
                })
            current_week["hours"] += chunk
            hours_left -= chunk
            hours_remaining_this_week -= chunk

            if hours_remaining_this_week == 0:
                weeks.append(current_week)
                week_num += 1
                current_date += timedelta(weeks=1)
                hours_remaining_this_week = hours_per_week
                current_week = {
                    "week": week_num,
                    "start_date": current_date.isoformat(),
                    "courses": [],
                    "hours": 0,
                }

    if current_week["courses"]:
        weeks.append(current_week)

    completion_date = current_date + timedelta(weeks=1)
    total_hours = sum(cm[cid]["duration_hours"] for cid in course_ids if cid in cm)

    return {
        "weeks": weeks,
        "total_weeks": len(weeks),
        "total_hours": total_hours,
        "hours_per_week": hours_per_week,
        "estimated_completion": completion_date.isoformat(),
    }
