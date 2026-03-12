"""
test_audio_schema.py – Unit and integration tests for audio narration fields.

Unit tests (no API key / network needed):
    - Lesson.audio_url default is None
    - Course.narration_url default is None
    - GenerateCourseRequest.with_audio defaults to True

Integration tests (require GEMINI_API_KEY):
    - POST /api/generate-course with with_audio=True includes audio_url key
      in each lesson (value may be None if TTS fails, but key must exist).
    - POST /api/generate-course with with_audio=False has audio_url=null.
    - GET /api/courses/{id} returns the course with audio fields.
    - POST /api/courses/{id}/generate-audio updates audio_url fields.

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


def test_lesson_audio_url_default_none() -> None:
    """Lesson.audio_url should default to None when not provided."""
    lesson = Lesson(
        title="Intro",
        summary="A short intro.",
        sections=[Section(title="S1", content="Content here.")],
        quiz=[QuizQuestion(question="Q?", options=["A. X", "B. Y", "C. Z", "D. W"], answer="A. X")],
    )
    assert lesson.audio_url is None


def test_lesson_audio_url_can_be_set() -> None:
    """Lesson.audio_url should accept a string URL."""
    lesson = Lesson(
        title="Intro",
        summary="A short intro.",
        sections=[Section(title="S1", content="Content here.")],
        quiz=[QuizQuestion(question="Q?", options=["A. X", "B. Y", "C. Z", "D. W"], answer="A. X")],
        audio_url="https://example.com/audio/lesson_0.wav",
    )
    assert lesson.audio_url == "https://example.com/audio/lesson_0.wav"


def test_course_narration_url_default_none() -> None:
    """Course.narration_url is optional and defaults to None."""
    course = Course(topic="Math", level="beginner", num_lessons=1, lessons=[])
    assert course.narration_url is None


def test_generate_course_request_with_audio_default_true() -> None:
    """GenerateCourseRequest.with_audio should default to True."""
    req = GenerateCourseRequest(topic="Python", level="beginner", num_lessons=1)
    assert req.with_audio is True


def test_generate_course_request_with_audio_can_be_false() -> None:
    """GenerateCourseRequest.with_audio can be explicitly set to False."""
    req = GenerateCourseRequest(topic="Python", level="beginner", num_lessons=1, with_audio=False)
    assert req.with_audio is False


# ---------------------------------------------------------------------------
# Integration tests – require GEMINI_API_KEY
# ---------------------------------------------------------------------------


def test_generate_course_response_contains_audio_url_key() -> None:
    """
    POST /api/generate-course must include 'audio_url' key in every lesson,
    even if TTS fails (value may be null, but key must be present in JSON).
    """
    response = client.post(
        "/api/generate-course",
        json={"topic": "Python variables", "level": "beginner", "num_lessons": 1, "with_audio": True},
    )
    assert response.status_code == 200, f"Unexpected status: {response.status_code} – {response.text}"

    data = response.json()
    assert "course" in data

    course = data["course"]
    assert "lessons" in course

    for i, lesson in enumerate(course["lessons"]):
        assert "audio_url" in lesson, (
            f"Lesson {i} is missing 'audio_url' key in JSON response"
        )


def test_generate_course_with_audio_false_audio_url_is_null() -> None:
    """
    POST with with_audio=False → each lesson's audio_url must be null.
    """
    response = client.post(
        "/api/generate-course",
        json={"topic": "JavaScript closures", "level": "intermediate", "num_lessons": 1, "with_audio": False},
    )
    assert response.status_code == 200, f"Unexpected status: {response.status_code} – {response.text}"

    data = response.json()
    for i, lesson in enumerate(data["course"]["lessons"]):
        assert "audio_url" in lesson, f"Lesson {i} missing 'audio_url' key"
        assert lesson["audio_url"] is None, (
            f"Lesson {i} expected audio_url=null but got: {lesson['audio_url']}"
        )


def test_get_course_by_id_returns_course_with_audio_fields() -> None:
    """
    POST generate-course then GET /api/courses/{id} – should return the
    same course including audio_url keys on each lesson.
    """
    # Create a course (skip audio to be fast; we only need the store roundtrip)
    post_resp = client.post(
        "/api/generate-course",
        json={"topic": "CSS flexbox", "level": "beginner", "num_lessons": 1, "with_audio": False},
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
        assert "audio_url" in lesson, f"Lesson {i} missing 'audio_url' in GET response"


def test_get_course_not_found() -> None:
    """GET /api/courses/<unknown> should return 404."""
    response = client.get("/api/courses/non-existent-id")
    assert response.status_code == 404
