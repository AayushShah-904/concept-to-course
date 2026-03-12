"""
test_generate_course.py – Integration tests for the /api/generate-course endpoint.

These tests make real requests to the Gemini API.
Ensure GEMINI_API_KEY is set in your environment (or backend/.env) before running.

Run:
    cd backend
    pytest tests/ -v
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


def test_health() -> None:
    """GET /health should return 200 with status ok."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# ---------------------------------------------------------------------------
# Course generation
# ---------------------------------------------------------------------------


def test_generate_course_basic() -> None:
    """
    POST /api/generate-course with a small request should return a fully
    structured Course with the correct number of lessons and non-empty sections.
    """
    payload = {
        "topic": "Operating Systems basics",
        "level": "3rd-year CS",
        "num_lessons": 2,
    }

    response = client.post("/api/generate-course", json=payload)

    # 1. Status must be 200
    assert response.status_code == 200, (
        f"Expected 200 but got {response.status_code}. Body: {response.text}"
    )

    data = response.json()

    # 2. Top-level key must be "course"
    assert "course" in data, f"Missing 'course' key in response: {data}"

    course = data["course"]

    # 3. Lesson count must match the request
    assert "lessons" in course, "Course is missing 'lessons' key"
    assert len(course["lessons"]) == 2, (
        f"Expected 2 lessons but got {len(course['lessons'])}"
    )

    # 4. Each lesson must have non-empty sections
    for i, lesson in enumerate(course["lessons"]):
        assert "sections" in lesson, f"Lesson {i} is missing 'sections'"
        assert len(lesson["sections"]) > 0, f"Lesson {i} has no sections"
        for j, section in enumerate(lesson["sections"]):
            assert section.get("title"), f"Lesson {i}, section {j} has no title"
            assert section.get("content"), f"Lesson {i}, section {j} has no content"

    # 5. Each lesson must have quiz questions
    for i, lesson in enumerate(course["lessons"]):
        assert "quiz" in lesson, f"Lesson {i} is missing 'quiz'"
        assert len(lesson["quiz"]) > 0, f"Lesson {i} has no quiz questions"


def test_generate_course_num_lessons_clamping() -> None:
    """
    Requesting num_lessons outside the 1-5 range should be rejected by Pydantic
    (FastAPI returns 422).
    """
    # Too large
    response = client.post(
        "/api/generate-course",
        json={"topic": "Math", "level": "high school", "num_lessons": 99},
    )
    assert response.status_code == 422

    # Zero
    response = client.post(
        "/api/generate-course",
        json={"topic": "Math", "level": "high school", "num_lessons": 0},
    )
    assert response.status_code == 422


def test_generate_course_missing_fields() -> None:
    """Missing required fields should return 422 Unprocessable Entity."""
    response = client.post("/api/generate-course", json={"topic": "Math"})
    assert response.status_code == 422
