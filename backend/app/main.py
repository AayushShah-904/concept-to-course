"""
main.py – FastAPI application entry point.

Endpoints:
    GET  /health                                      → {"status": "ok"}
    POST /api/generate-course                         → GenerateCourseResponse
    GET  /api/courses/{course_id}                     → Course
    GET  /api/courses/{course_id}/download-pdf        → PDF file
    POST /api/courses/{course_id}/generate-audio      → Course (audio_info updated)
    POST /api/courses/{course_id}/generate-images     → Course (image_info updated)

FIXES applied:
  1. Removed imports of .api.chat / .api.audio routers (those files didn't exist →
     app crashed on startup with ImportError).
  2. All file-system paths (generated/, generated_md/) are now anchored to the
     project root via BASE_DIR so they resolve correctly regardless of the
     directory uvicorn is launched from.
  3. StaticFiles directory now uses the same absolute BASE_DIR path.
"""

from __future__ import annotations

import logging
import uuid
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .audio import synthesize_lesson_narration
from .gemini_client import generate_course_text
from .models import Course, GenerateCourseRequest, GenerateCourseResponse
from .storage import save_audio_bytes
from .store import get_course, save_course
from .markdown_export import course_to_markdown
from .pdf_export import markdown_file_to_pdf_bytes
from .images import generate_and_save_lesson_image

# ---------------------------------------------------------------------------
# Paths  (FIX: absolute, anchored to project root)
# ---------------------------------------------------------------------------
_HERE = Path(__file__).resolve().parent   # …/app/
BASE_DIR = _HERE.parent                   # …/<project_root>/
GENERATED_DIR = BASE_DIR / "generated"
GENERATED_MD_DIR = BASE_DIR / "generated_md"

GENERATED_DIR.mkdir(parents=True, exist_ok=True)
GENERATED_MD_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Concept-to-Course API",
    description="Generate structured course outlines powered by Google Gemini, with TTS narration.",
    version="2.0.0",
)

# FIX: mount with the same absolute path used when writing files
app.mount("/static", StaticFiles(directory=str(GENERATED_DIR)), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# NOTE: .api.chat and .api.audio routers were imported here but those files
# did not exist, causing an ImportError on startup.  Add them back once the
# api/ sub-package is created.

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


async def _generate_audio_for_course(course: Course) -> None:
    """Generate TTS narration for each lesson (in-place mutation)."""
    if not course.id:
        return

    for i, lesson in enumerate(course.lessons):
        try:
            narration_text = f"{lesson.title}. {lesson.summary}"
            audio_bytes = await synthesize_lesson_narration(narration_text)
            lesson.audio_info = await save_audio_bytes(
                course_id=course.id,
                lesson_index=i,
                audio_bytes=audio_bytes,
            )
            logger.info("Audio ready | course=%s | lesson=%d | url=%s", course.id, i, lesson.audio_info)
        except Exception as exc:
            logger.error("TTS failed for lesson %d (%r): %s", i, lesson.title, exc)
            lesson.audio_info = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/health", tags=["meta"])
async def health_check() -> dict[str, str]:
    """Simple health check endpoint."""
    return {"status": "ok"}


@app.post("/api/generate-course", response_model=GenerateCourseResponse, tags=["courses"])
async def generate_course(request: GenerateCourseRequest) -> GenerateCourseResponse:
    """
    Generate a structured course outline from a topic, level, and lesson count.
    """
    num_lessons = max(1, min(request.num_lessons, 5))

    logger.info(
        "Received generate-course | topic=%r | level=%r | num_lessons=%d",
        request.topic,
        request.level,
        num_lessons,
    )

    # ── Step 1: generate course text via Gemini ──────────────────────────────
    try:
        raw_json = await generate_course_text(
            topic=request.topic,
            level=request.level,
            num_lessons=num_lessons,
        )
    except RuntimeError as exc:
        logger.error("Gemini call failed: %s", exc)
        raise HTTPException(status_code=502, detail=f"AI generation error: {exc}") from exc
    except Exception as exc:
        logger.exception("Unexpected error during course generation")
        raise HTTPException(status_code=500, detail="Internal server error") from exc

    # ── Step 2: parse & validate JSON ────────────────────────────────────────
    try:
        course = Course.model_validate_json(raw_json)
    except Exception as exc:
        logger.error("Failed to parse Gemini JSON into Course model: %s", exc)
        raise HTTPException(
            status_code=502,
            detail=f"AI response did not match expected schema: {exc}",
        ) from exc

    # ── Step 3: assign stable ID ──────────────────────────────────────────────
    if not course.id:
        course.id = str(uuid.uuid4())

    # ── Step 4: save markdown (FIX: use absolute path) ───────────────────────
    try:
        md_content = course_to_markdown(course)
        md_path = GENERATED_MD_DIR / f"{course.id}.md"
        md_path.write_text(md_content, encoding="utf-8")
        course.markdown_path = str(md_path)
        logger.info("Markdown saved to %s", md_path)
    except Exception as exc:
        logger.error("Failed to generate/save markdown: %s", exc)

    # ── Step 5: persist to store ──────────────────────────────────────────────
    save_course(course)

    logger.info("Course ready | id=%s | lessons=%d", course.id, len(course.lessons))
    return GenerateCourseResponse(course=course)


@app.get("/api/courses/{course_id}", response_model=Course, tags=["courses"])
async def get_course_by_id(course_id: str) -> Course:
    """Retrieve a previously generated course by its ID."""
    course = get_course(course_id)
    if course is None:
        raise HTTPException(status_code=404, detail=f"Course '{course_id}' not found.")
    return course


@app.get("/api/courses/{course_id}/download-pdf", tags=["courses"])
async def download_course_pdf(course_id: str) -> Response:
    """Download the course as a PDF file."""
    course = get_course(course_id)
    if course is None:
        raise HTTPException(status_code=404, detail=f"Course '{course_id}' not found.")

    md_path = course.markdown_path
    if not md_path or not os.path.exists(md_path):
        try:
            md_content = course_to_markdown(course)
            new_md_path = GENERATED_MD_DIR / f"{course.id}.md"
            new_md_path.write_text(md_content, encoding="utf-8")
            course.markdown_path = str(new_md_path)
            save_course(course)
            md_path = str(new_md_path)
        except Exception as exc:
            logger.error("Failed to generate markdown for PDF: %s", exc)
            raise HTTPException(status_code=500, detail="Failed to prepare course document") from exc

    try:
        pdf_bytes = await markdown_file_to_pdf_bytes(md_path)
    except Exception as exc:
        logger.error("Failed to generate PDF from markdown: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to generate PDF") from exc

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{course_id}.pdf"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )


@app.post(
    "/api/courses/{course_id}/generate-audio",
    response_model=Course,
    tags=["courses"],
)
async def generate_audio_for_existing_course(course_id: str) -> Course:
    """(Re-)generate TTS audio narrations for every lesson in an existing course."""
    course = get_course(course_id)
    if course is None:
        raise HTTPException(status_code=404, detail=f"Course '{course_id}' not found.")

    logger.info("Generating audio narrations for course %s …", course_id)
    await _generate_audio_for_course(course)
    save_course(course)
    logger.info("Audio generation complete for course %s.", course_id)
    return course


@app.post(
    "/api/courses/{course_id}/generate-images",
    response_model=Course,
    tags=["courses"],
)
async def generate_images_for_course(course_id: str) -> Course:
    """Generates Imagen 4 images for every lesson in a course."""
    course = get_course(course_id)
    if course is None:
        raise HTTPException(status_code=404, detail=f"Course '{course_id}' not found.")

    logger.info("Generating images for course %s …", course_id)
    for i, lesson in enumerate(course.lessons):
        try:
            prompt = (
                f"A clean, modern diagram explaining {lesson.title} for a "
                f"{course.level} {course.topic} course. Key ideas: {lesson.summary}. "
                f"16:9 aspect ratio, minimal text."
            )
            lesson.image_info = await generate_and_save_lesson_image(course.id, i, prompt)
            logger.info("Image generated for lesson %d: %s", i, lesson.image_info)
        except Exception as exc:
            logger.error("Image generation failed for lesson %d: %s", i, exc)
            lesson.image_info = None

    save_course(course)
    logger.info("Image generation complete for course %s.", course_id)
    return course


# ---------------------------------------------------------------------------
# Dev runner
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
