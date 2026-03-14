"""
storage.py – Audio file persistence layer.

Saves MP3 audio to disk under <project_root>/generated/courses/{course_id}/audio/
and returns a URL that FastAPI's StaticFiles mount serves as /static/courses/...

FIX: Was using bare relative paths ("generated/...") which resolved relative to
     whatever directory uvicorn was launched from.  Now uses BASE_DIR derived
     from this file's location so the path is always correct.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

# Anchor all generated-file paths to the project root (two levels up from this file,
# i.e.  app/storage.py  →  app/  →  <project_root>/).
# Adjust the number of .parent calls if your package layout is different.
_HERE = Path(__file__).resolve().parent          # …/app/
BASE_DIR = _HERE.parent                          # …/<project_root>/
GENERATED_DIR = BASE_DIR / "generated"


async def save_audio_bytes(
    course_id: str,
    lesson_index: int,
    audio_bytes: bytes,
    content_type: str = "audio/mp3",
) -> str:
    """
    Saves audio to a local file and returns the URL path served by FastAPI.

    The file lands at:
        <project_root>/generated/courses/{course_id}/audio/lesson_{lesson_index}.mp3

    FastAPI serves it at:
        /static/courses/{course_id}/audio/lesson_{lesson_index}.mp3

    (Because main.py mounts  app.mount("/static", StaticFiles(directory=GENERATED_DIR)))
    """
    course_dir = GENERATED_DIR / "courses" / course_id / "audio"
    course_dir.mkdir(parents=True, exist_ok=True)

    filename = f"lesson_{lesson_index}.mp3"
    file_path = course_dir / filename

    with open(file_path, "wb") as f:
        f.write(audio_bytes)

    url = f"/static/courses/{course_id}/audio/{filename}"
    logger.info("Audio saved → %s  |  URL: %s", file_path, url)
    return url
