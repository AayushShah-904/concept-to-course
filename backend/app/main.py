"""
main.py – FastAPI application entry point.

Endpoints:
    GET  /health                                → {"status": "ok"}
    POST /api/generate-course                   → GenerateCourseResponse
    GET  /api/courses/{course_id}               → Course
    POST /api/courses/{course_id}/generate-audio → Course (with audio_url fields updated)
"""

from __future__ import annotations

import logging
import uuid
import os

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

app.mount("/static", StaticFiles(directory="static"), name="static")
# Allow all origins in development; tighten in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

# async def _generate_audio_for_course(course: Course) -> None:
#     """
#     Generate TTS narration for each lesson in the course (in-place mutation).

#     For each lesson, synthesizes the lesson summary as audio and stores it
#     via save_audio_bytes(). On failure, logs the error and leaves audio_url
#     as None — the rest of the course generation is NOT aborted.

#     The frontend can render:
#         <audio controls src="{lesson.audio_url}"></audio>

#     Frontend note: audio_url is a data:audio/wav;base64,... URL that works
#     directly in an <audio> tag. It can be large (~1 MB per lesson for a 30 s clip).
#     """
#     if not course.id:
#         return  # Should never happen – belt-and-suspenders

#     for i, lesson in enumerate(course.lessons):
#         try:
#             # Synthesize: lesson summary + title for richer narration context
#             narration_text = f"{lesson.title}. {lesson.summary}"
#             audio_bytes = await synthesize_lesson_narration(narration_text)
#             lesson.audio_url = await save_audio_bytes(
#                 course_id=course.id,
#                 lesson_index=i,
#                 audio_bytes=audio_bytes,
#             )
#             logger.info(
#                 "Audio ready | course=%s | lesson=%d | url_prefix=%s",
#                 course.id,
#                 i,
#                 lesson.audio_url[:60],
#             )
#         except Exception as exc:  # noqa: BLE001
#             logger.error(
#                 "TTS failed for lesson %d (%r) – skipping: %s",
#                 i,
#                 lesson.title,
#                 exc,
#             )
#             lesson.audio_url = None  # Non-fatal; keep audio_url absent

async def _generate_audio_for_course(course: Course) -> None:
    if not course.id:
        return 

    for i, lesson in enumerate(course.lessons):
        try:
            narration_text = f"{lesson.title}. {lesson.summary}"
            audio_bytes = await synthesize_lesson_narration(narration_text)
            
            # This now returns a URL like http://localhost:8000/static/audio/...
            lesson.audio_url = await save_audio_bytes(
                course_id=course.id,
                lesson_index=i,
                audio_bytes=audio_bytes,
            )
        except Exception as exc:
            logger.error(f"TTS failed for lesson {i}: {exc}")
            lesson.audio_url = None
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

    - **topic**: Subject of the course (e.g. "Python basics")
    - **level**: Target audience (e.g. "beginner", "3rd-year CS")
    - **num_lessons**: How many lessons to generate (1–5; validated by Pydantic)
    - **with_audio**: When `true` (default), each lesson will include an
      `audio_url` pointing to a synthesized TTS narration of the lesson
      summary. Set to `false` to skip audio for faster local development.
    """
    num_lessons = max(1, min(request.num_lessons, 5))

    logger.info(
        "Received generate-course | topic=%r | level=%r | num_lessons=%d | with_audio=%s",
        request.topic,
        request.level,
        num_lessons,
        request.with_audio,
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
        logger.debug("Raw JSON (first 1000 chars): %s", raw_json[:1000])
        raise HTTPException(
            status_code=502,
            detail=f"AI response did not match expected schema: {exc}",
        ) from exc

    # ── Step 3: assign stable ID ──────────────────────────────────────────────
    if not course.id:
        course.id = str(uuid.uuid4())

    # ── Step 4: optional TTS narration ─────────────────────────────────────
    if request.with_audio:
        logger.info("Generating audio narrations for course %s …", course.id)
        await _generate_audio_for_course(course)
    else:
        logger.info("with_audio=False → skipping TTS for course %s", course.id)

    # ── Step 5: persist to store ─────────────────────────────────────────────
    try:
        md_content = course_to_markdown(course)
        os.makedirs("generated_md", exist_ok=True)
        md_path = f"generated_md/{course.id}.md"
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md_content)
        course.markdown_path = md_path
        logger.info("Markdown saved to %s", md_path)
    except Exception as exc:
        logger.error("Failed to generate/save markdown: %s", exc)

    save_course(course)

    logger.info(
        "Course ready | id=%s | lessons=%d | audio=%s",
        course.id,
        len(course.lessons),
        request.with_audio,
    )
    return GenerateCourseResponse(course=course)


@app.get("/api/courses/{course_id}", response_model=Course, tags=["courses"])
async def get_course_by_id(course_id: str) -> Course:
    """
    Retrieve a previously generated course by its ID.

    Each lesson in the response includes an `audio_url` field:
    - If audio was generated, it contains a data-URL that the
      frontend can use directly as an `<audio>` source:
          ```html
          <audio controls src="{{ lesson.audio_url }}"></audio>
          ```
    - If audio was not generated (with_audio=False or TTS failed), the field
      is `null`.
    """
    course = get_course(course_id)
    if course is None:
        raise HTTPException(status_code=404, detail=f"Course '{course_id}' not found.")
    return course


@app.get("/api/courses/{course_id}/download-pdf", tags=["courses"])
async def download_course_pdf(course_id: str) -> Response:
    """
    Download the course as a PDF file.
    If the markdown version doesn't exist, it will be generated first.
    """
    course = get_course(course_id)
    if course is None:
        raise HTTPException(status_code=404, detail=f"Course '{course_id}' not found.")
        
    md_path = course.markdown_path
    if not md_path or not os.path.exists(md_path):
        try:
            md_content = course_to_markdown(course)
            os.makedirs("generated_md", exist_ok=True)
            md_path = f"generated_md/{course.id}.md"
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(md_content)
            course.markdown_path = md_path
            save_course(course)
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
        headers={"Content-Disposition": f'attachment; filename="{course_id}.pdf"',"Content-Length": str(len(pdf_bytes))}
    )


@app.post(
    "/api/courses/{course_id}/generate-audio",
    response_model=Course,
    tags=["courses"],
)
async def generate_audio_for_existing_course(course_id: str) -> Course:
    """
    (Re-)generate TTS audio narrations for every lesson in an existing course.

    Use this endpoint to:
    - Add audio to a course that was created with `with_audio=false`.
    - Re-generate audio after editing lesson content.

    The updated course (with `audio_url` on each lesson) is returned and
    persisted to the in-memory store.
    """
    course = get_course(course_id)
    if course is None:
        raise HTTPException(status_code=404, detail=f"Course '{course_id}' not found.")

    logger.info("Generating audio narrations for existing course %s …", course_id)
    await _generate_audio_for_course(course)
    save_course(course)  # persist updated audio_url values

    logger.info("Audio generation complete for course %s.", course_id)
    return course


# ---------------------------------------------------------------------------
# Dev runner
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
