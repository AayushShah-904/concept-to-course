"""
store.py – Lightweight in-memory course store.

Serves as a stand-in for Firestore while the project is in early development.
Drop-in replacement: swap the impl here when Firestore is ready.

Exposes:
    save_course(course: Course) -> None
    get_course(course_id: str) -> Course | None
    list_courses() -> list[Course]
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .models import Course

logger = logging.getLogger(__name__)

# Module-level dict: course_id -> Course
_courses: dict[str, "Course"] = {}


def save_course(course: "Course") -> None:
    """Upsert a course into the in-memory store."""
    if course.id is None:
        raise ValueError("Cannot save a Course without an id.")
    _courses[course.id] = course
    logger.info("Course saved to store | id=%s", course.id)


def get_course(course_id: str) -> "Course | None":
    """Return the stored Course or None if not found."""
    return _courses.get(course_id)


def list_courses() -> list["Course"]:
    """Return all stored courses (most recently added last)."""
    return list(_courses.values())
