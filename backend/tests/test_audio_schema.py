"""
test_audio_schema.py – Unit and integration tests for audio narration fields.

Unit tests (no API key / network needed):
    - Lesson.audio_info default is None
    - Course.narration_url default is None

Integration tests (require GEMINI_API_KEY):
    - GET /api/courses/{id} returns the course with audio fields.
    - POST /api/courses/{id}/generate-audio updates audio_info fields.

Run:
    cd backend
    pytest tests/ -v
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import Course, GenerateCourseRequest, Lesson, QuizQuestion, Section

client = TestClient(app)


# ---------------------------------------------------------------------------
# Unit tests – Pydantic schema (no I/O)
# ---------------------------------------------------------------------------


def test_lesson_audio_info_default_none() -> None:
    """Lesson.audio_info should default to None when not provided."""
    lesson = Lesson(
        title="Intro",
        summary="A short intro.",
        sections=[Section(title="S1", content="Content here.")],
        quiz=[QuizQuestion(question="Q?", options=["A. X", "B. Y", "C. Z", "D. W"], answer="A. X")],
    )
    assert lesson.audio_info is None


def test_lesson_audio_info_can_be_set() -> None:
    """Lesson.audio_info should accept a string URL."""
    lesson = Lesson(
        title="Intro",
        summary="A short intro.",
        sections=[Section(title="S1", content="Content here.")],
        quiz=[QuizQuestion(question="Q?", options=["A. X", "B. Y", "C. Z", "D. W"], answer="A. X")],
        audio_info="https://example.com/audio/lesson_0.wav",
    )
    assert lesson.audio_info == "https://example.com/audio/lesson_0.wav"


def test_course_narration_url_default_none() -> None:
    """Course.narration_url is optional and defaults to None."""
    course = Course(topic="Math", level="beginner", num_lessons=1, lessons=[])
    assert course.narration_url is None


def test_generate_course_response_contains_info_keys() -> None:
    """
    POST /api/generate-course must include 'audio_info' and 'image_info' keys in every lesson,
    even if they are initialized as null.
    """
    response = client.post(
        "/api/generate-course",
        json={"topic": "Python variables", "level": "beginner", "num_lessons": 1},
    )
    assert response.status_code == 200, f"Unexpected status: {response.status_code} – {response.text}"

    data = response.json()
    assert "course" in data

    course = data["course"]
    assert "lessons" in course

    for i, lesson in enumerate(course["lessons"]):
        assert "audio_info" in lesson, (
            f"Lesson {i} is missing 'audio_info' key in JSON response"
        )
        assert "image_info" in lesson, (
            f"Lesson {i} is missing 'image_info' key in JSON response"
        )


def test_get_course_by_id_returns_course_with_info_fields() -> None:
    """
    POST generate-course then GET /api/courses/{id} – should return the
    same course including audio_info keys on each lesson.
    """
    # Create a course 
    post_resp = client.post(
        "/api/generate-course",
        json={"topic": "CSS flexbox", "level": "beginner", "num_lessons": 1},
    )
    assert post_resp.status_code == 200

    course_id = post_resp.json()["course"]["id"]
    assert course_id, "Expected a non-empty course id"

    # Fetch the stored course
    get_resp = client.get(f"/api/courses/{course_id}")
    assert get_resp.status_code == 200, f"GET returned {get_resp.status_code}: {get_resp.text}"

    fetched = get_resp.json()
    assert fetched["id"] == course_id
    for i, lesson in enumerate(fetched["lessons"]):
        assert "audio_info" in lesson, f"Lesson {i} missing 'audio_info' in GET response"
        assert "image_info" in lesson, f"Lesson {i} missing 'image_info' in GET response"


def test_get_course_not_found() -> None:
    """GET /api/courses/<unknown> should return 404."""
    response = client.get("/api/courses/non-existent-id")
    assert response.status_code == 404
