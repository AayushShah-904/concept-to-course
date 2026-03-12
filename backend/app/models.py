"""
models.py – Pydantic schemas for the concept-to-course application.
"""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Course content models
# ---------------------------------------------------------------------------


class QuizQuestion(BaseModel):
    """A single quiz question with multiple-choice options and an answer."""

    question: str
    options: Optional[list[str]] = None
    answer: Optional[str] = None


class Section(BaseModel):
    """A subsection within a lesson."""

    title: str
    content: str
    image_url: Optional[str] = None  # Reserved for Day 2+ image generation


class Lesson(BaseModel):
    """A single lesson inside a course."""

    title: str
    summary: str
    sections: list[Section]
    quiz: list[QuizQuestion]
    audio_url: Optional[str] = None  # URL to lesson summary narration audio


class Course(BaseModel):
    """The top-level course object."""

    id: Optional[str] = None
    topic: str
    level: str
    num_lessons: int
    lessons: list[Lesson]
    narration_url: Optional[str] = None  # Reserved: full course narration (stretch goal)
    markdown_path: Optional[str] = None  # Local path to generated markdown file


# ---------------------------------------------------------------------------
# FastAPI request / response models
# ---------------------------------------------------------------------------


class GenerateCourseRequest(BaseModel):
    topic: str = Field(..., min_length=3, max_length=200, description="Course topic")
    level: str = Field(
        ..., min_length=2, max_length=100, description="Target audience / difficulty level"
    )
    num_lessons: int = Field(
        default=3, ge=1, le=5, description="Number of lessons to generate (1–5)"
    )
    with_audio: bool = Field(
        default=True,
        description="Generate TTS narration for each lesson summary (set False to skip for faster dev)",
    )


class GenerateCourseResponse(BaseModel):
    course: Course
