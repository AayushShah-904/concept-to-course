"""
config.py – Application settings loaded from environment variables.
"""

import os
from dotenv import load_dotenv

# Load .env file when running locally
load_dotenv()

GEMINI_API_KEY: str = os.environ.get("GEMINI_API_KEY", "")
GEMINI_TEXT_MODEL: str = os.environ.get("GEMINI_TEXT_MODEL", "gemini-2.5-flash")

# ---------------------------------------------------------------------------
# Gemini TTS settings
# ---------------------------------------------------------------------------
# Model name for text-to-speech (Preview as of 2025-03)
GEMINI_TTS_MODEL: str = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
# Voice name – see https://ai.google.dev/gemini-api/docs/speech-generation#voices
GEMINI_TTS_VOICE: str = os.environ.get("GEMINI_TTS_VOICE", "Kore")

# GEMINI_TTS_VOICE=Kore

if not GEMINI_API_KEY:
    import warnings
    warnings.warn(
        "GEMINI_API_KEY is not set. "
        "Create a .env file in backend/ with GEMINI_API_KEY=<your-key>.",
        stacklevel=2,
    )
