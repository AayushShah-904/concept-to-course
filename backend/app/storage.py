# """
# storage.py – Audio file persistence layer.

# Encodes audio as Base64 data-URLs for easy playback in the frontend without
# requiring external storage during development.

# Exposes:
#     save_audio_bytes(course_id, lesson_index, audio_bytes, content_type) -> str
#         Returns a data:audio/wav;base64,... string for use in <audio src="...">.
# """

# from __future__ import annotations

# import base64
# import logging
# import os

# logger = logging.getLogger(__name__)


# async def save_audio_bytes(
#     course_id: str,
#     lesson_index: int,
#     audio_bytes: bytes,
#     content_type: str = "audio/wav",
# ) -> str:
#     """
#     Persist lesson audio as a data-URL the frontend can use.

#     Returns a data:audio/wav;base64,<b64> URL that browsers can play
#     directly via <audio src="...">.

#     Args:
#         course_id:     Unique course identifier (not used in data-URL but kept for API stability).
#         lesson_index:  0-based lesson position (not used in data-URL but kept for API stability).
#         audio_bytes:   Raw audio file bytes (WAV expected by default).
#         content_type:  MIME type for the data URL.

#     Returns:
#         A Base64 data-URL string.
#     """
#     return _to_data_url(audio_bytes, content_type)


# def _to_data_url(audio_bytes: bytes, content_type: str) -> str:
#     """Encode audio as a base64 data-URL (browser-compatible)."""
#     b64 = base64.b64encode(audio_bytes).decode("ascii")
#     data_url = f"data:{content_type};base64,{b64}"
#     logger.info("Returning data-URL for audio (size=%d bytes).", len(audio_bytes))
#     return data_url

# # Define where to save audio files
# STORAGE_DIR = "static/audio"
# os.makedirs(STORAGE_DIR, exist_ok=True)

# def save_audio_locally(audio_bytes: bytes, filename: str) -> str:
#     """Saves audio bytes to disk and returns a local URL."""
#     file_path = os.path.join(STORAGE_DIR, filename)
    
#     with open(file_path, "wb") as f:
#         f.read(audio_bytes)
    
#     # Return the URL path that the browser will use
#     return f"/static/audio/{filename}"

import os
import logging

logger = logging.getLogger(__name__)

# Create the directory if it doesn't exist
STORAGE_DIR = "static/audio"
os.makedirs(STORAGE_DIR, exist_ok=True)

async def save_audio_bytes(
    course_id: str,
    lesson_index: int,
    audio_bytes: bytes,
    content_type: str = "audio/wav",
) -> str:
    """
    Saves audio to a local file and returns a clickable URL.
    """
    # Create a unique filename
    filename = f"{course_id}_lesson_{lesson_index}.wav"
    file_path = os.path.join(STORAGE_DIR, filename)
    
    # Save the actual file to your computer
    with open(file_path, "wb") as f:
        f.write(audio_bytes)
    
    # This is the URL that FastAPI will serve via the static mount
    # Change 'localhost:8000' if you move to a different port
    url = f"http://localhost:8000/static/audio/{filename}"
    
    logger.info(f"Audio saved to {file_path}. URL: {url}")
    return url