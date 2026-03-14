"""
gemini_client.py – Thin async wrapper around the Google GenAI SDK.

Exposes:
    generate_course_text(topic, level, num_lessons) -> str
        Calls the Gemini Flash text model and returns raw JSON text.

FIX: Was using synchronous client.models.generate_content() inside an async
     function, blocking the entire event loop. Now uses client.aio (async) API.
"""

from __future__ import annotations

import json
import logging
import textwrap
from google import genai
from google.genai import types

from .config import GEMINI_API_KEY, GEMINI_TEXT_MODEL

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Single shared client (module-level singleton)
# ---------------------------------------------------------------------------
_client: genai.Client | None = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


# ---------------------------------------------------------------------------
# Prompt builder
# ---------------------------------------------------------------------------

_JSON_SCHEMA = textwrap.dedent("""\
{
  "topic": "<string>",
  "level": "<string>",
  "num_lessons": <integer>,
  "lessons": [
    {
      "title": "<string>",
      "summary": "<2-3 sentence summary>",
      "sections": [
        {
          "title": "<string>",
          "content": "<150-200 word explanation>",
          "image_url": null
        }
      ],
      "quiz": [
        {
          "question": "<string>",
          "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
          "answer": "<e.g. A. ...>"
        }
      ]
    }
  ]
}
""")


def _build_prompt(topic: str, level: str, num_lessons: int) -> str:
    return textwrap.dedent(f"""\
        You are an expert curriculum designer.
        Generate a complete course outline in STRICT JSON format.

        Requirements:
        - Topic: {topic}
        - Target audience / level: {level}
        - Exactly {num_lessons} lesson(s)
        - Each lesson must have:
            * A clear title
            * A summary (2–3 sentences)
            * 2 to 3 sections, each with:
                - A section title
                - A thorough content explanation (~150–200 words)
                - "image_url" always set to null
            * Exactly 3 quiz questions, each with:
                - "question": a concise question string
                - "options": exactly 4 strings labeled "A. ...", "B. ...", "C. ...", "D. ..."
                - "answer": the full correct option string (e.g. "A. Paris")

        Output rules (CRITICAL – do NOT deviate):
        1. Respond with ONLY valid JSON. No markdown fences, no comments, no prose before or after.
        2. The JSON must exactly match this schema:

        {_JSON_SCHEMA}

        3. "num_lessons" in the JSON must equal the integer {num_lessons}.
        4. All string values must be properly escaped.
        5. Do not include any text outside the JSON object.
    """)


# ---------------------------------------------------------------------------
# Public async interface
# ---------------------------------------------------------------------------


async def generate_course_text(topic: str, level: str, num_lessons: int) -> str:
    """
    Calls the Gemini Flash text model and returns a raw JSON string
    representing a structured course outline.

    Args:
        topic: The subject of the course (e.g. "Python basics").
        level: The target audience (e.g. "beginner", "3rd-year CS student").
        num_lessons: Number of lessons to generate (1–5).

    Returns:
        A raw JSON string conforming to the Course schema.

    Raises:
        RuntimeError: If the Gemini API call fails or returns empty content.
    """
    client = _get_client()
    prompt = _build_prompt(topic, level, num_lessons)

    logger.info(
        "Calling Gemini model=%s | topic=%r | level=%r | num_lessons=%d",
        GEMINI_TEXT_MODEL,
        topic,
        level,
        num_lessons,
    )

    # FIX: Use client.aio (async) instead of client.models (sync) to avoid
    # blocking FastAPI's event loop during the (potentially long) API call.
    response = await client.aio.models.generate_content(
        model=GEMINI_TEXT_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.4,
            max_output_tokens=8192,
        ),
    )

    raw_text: str = response.text or ""
    if not raw_text.strip():
        raise RuntimeError("Gemini returned an empty response.")

    # Strip accidental markdown fences (```) that the model may include
    raw_text = raw_text.strip()
    if raw_text.startswith("```"):
        lines = raw_text.splitlines()
        inner_lines = lines[1:] if lines[-1].strip() == "```" else lines[1:]
        if inner_lines and inner_lines[-1].strip() == "```":
            inner_lines = inner_lines[:-1]
        raw_text = "\n".join(inner_lines).strip()

    # Quick sanity-check: must be valid JSON
    try:
        json.loads(raw_text)
    except json.JSONDecodeError as exc:
        logger.error("Gemini response is not valid JSON: %s", raw_text[:500])
        raise RuntimeError(f"Gemini response could not be parsed as JSON: {exc}") from exc

    logger.info("Gemini response received successfully (length=%d chars).", len(raw_text))
    return raw_text
