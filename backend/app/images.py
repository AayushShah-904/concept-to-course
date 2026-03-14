"""
images.py – Generate images for course lessons.

Primary:  imagen-4.0-fast-generate-001  (generate_images API, in your model list)
Fallback: generates a clean PIL placeholder image so the app never crashes on
          quota exhaustion or API errors.
"""

from __future__ import annotations

import io
import uuid
import logging
from pathlib import Path

from google import genai
from google.genai import types
from PIL import Image as PIL_Image, ImageDraw, ImageFont

from .config import GEMINI_API_KEY

logger = logging.getLogger(__name__)

IMAGE_MODEL = "imagen-4.0-fast-generate-001"

_HERE = Path(__file__).resolve().parent
BASE_DIR = _HERE.parent
GENERATED_DIR = BASE_DIR / "generated"

_client: genai.Client | None = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def _make_placeholder(prompt: str) -> PIL_Image.Image:
    """
    Creates a simple 1280x720 placeholder image with the prompt text.
    Used as fallback when the API quota is exhausted or unavailable.
    """
    img = PIL_Image.new("RGB", (1280, 720), color=(30, 30, 46))
    draw = ImageDraw.Draw(img)

    # Draw a border
    draw.rectangle([10, 10, 1269, 709], outline=(99, 102, 241), width=4)

    # Title label
    draw.text((40, 40), "Course Diagram", fill=(167, 139, 250))

    # Wrap and draw the prompt text
    words = prompt.split()
    lines, line = [], []
    for word in words:
        line.append(word)
        if len(" ".join(line)) > 60:
            lines.append(" ".join(line[:-1]))
            line = [word]
    if line:
        lines.append(" ".join(line))

    y = 120
    for text_line in lines[:10]:
        draw.text((40, y), text_line, fill=(205, 214, 244))
        y += 36

    return img


async def generate_lesson_image_impl(prompt: str) -> PIL_Image.Image:
    """
    Generate an image via imagen-4.0-fast-generate-001.
    Falls back to a PIL placeholder if the API quota is exhausted.
    """
    client = _get_client()
    logger.info("Generating image | model=%s | prompt=%r", IMAGE_MODEL, prompt[:80])

    try:
        result = await client.aio.models.generate_images(
            model=IMAGE_MODEL,
            prompt=prompt,
            config=types.GenerateImagesConfig(
                number_of_images=1,
                aspect_ratio="16:9",
            ),
        )

        if not result.generated_images:
            raise RuntimeError("API returned no images.")

        raw = result.generated_images[0].image.image_bytes
        return PIL_Image.open(io.BytesIO(raw))

    except Exception as exc:
        logger.warning(
            "Image API failed (%s) — using placeholder image instead.", exc
        )
        return _make_placeholder(prompt)


async def generate_and_save_lesson_image(course_id: str, lesson_index: int, prompt: str) -> str:
    """
    Generates (or falls back to a placeholder) and saves the image locally.

    Saves to:   <project_root>/generated/courses/{course_id}/images/lesson_{n}_{hash}.jpeg
    Serves at:  /static/courses/{course_id}/images/lesson_{n}_{hash}.jpeg
    """
    pil_image = await generate_lesson_image_impl(prompt)

    save_dir = GENERATED_DIR / "courses" / course_id / "images"
    save_dir.mkdir(parents=True, exist_ok=True)

    filename = f"lesson_{lesson_index}_{uuid.uuid4().hex[:8]}.jpeg"
    filepath = save_dir / filename

    if pil_image.mode != "RGB":
        pil_image = pil_image.convert("RGB")

    pil_image.save(filepath, format="JPEG", quality=85)

    url = f"/static/courses/{course_id}/images/{filename}"
    logger.info("Image saved → %s  |  URL: %s", filepath, url)
    return url



async def generate_and_save_lesson_image(course_id: str, lesson_index: int, prompt: str) -> str:
    """
    Generates an image and saves it to:
        <project_root>/generated/courses/{course_id}/images/lesson_{index}_{hash}.jpeg

    Returns the FastAPI-served URL:
        /static/courses/{course_id}/images/lesson_{index}_{hash}.jpeg
    """
    pil_image = await generate_lesson_image_impl(prompt)

    save_dir = GENERATED_DIR / "courses" / course_id / "images"
    save_dir.mkdir(parents=True, exist_ok=True)

    filename = f"lesson_{lesson_index}_{uuid.uuid4().hex[:8]}.jpeg"
    filepath = save_dir / filename

    if pil_image.mode != "RGB":
        pil_image = pil_image.convert("RGB")

    pil_image.save(filepath, format="JPEG", quality=85)

    url = f"/static/courses/{course_id}/images/{filename}"
    logger.info("Image saved → %s  |  URL: %s", filepath, url)
    return url
