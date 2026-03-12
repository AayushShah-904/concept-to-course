"""
audio.py – Gemini TTS narration synthesis.

Exposes:
    synthesize_lesson_narration(text, voice) -> bytes
        Calls the Gemini TTS model and returns a WAV file as raw bytes.
"""

from __future__ import annotations

import io
import logging
import wave

from google import genai
from google.genai import types

from .config import GEMINI_API_KEY, GEMINI_TTS_MODEL, GEMINI_TTS_VOICE

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Shared Gemini client (re-used from gemini_client.py pattern)
# ---------------------------------------------------------------------------
_tts_client: genai.Client | None = None


def _get_tts_client() -> genai.Client:
    global _tts_client
    if _tts_client is None:
        _tts_client = genai.Client(api_key=GEMINI_API_KEY)
    return _tts_client


# ---------------------------------------------------------------------------
# WAV packaging helper
# ---------------------------------------------------------------------------

def _pcm_to_wav(pcm_bytes: bytes, channels: int = 1, rate: int = 24000, sample_width: int = 2) -> bytes:
    """Wrap raw PCM bytes in a WAV container and return the WAV bytes."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(rate)
        wf.writeframes(pcm_bytes)
    buf.seek(0)
    return buf.read()


# ---------------------------------------------------------------------------
# Public async interface
# ---------------------------------------------------------------------------

async def synthesize_lesson_narration(text: str, voice: str | None = None) -> bytes:
    """
    Given lesson text, use Gemini text-to-speech to synthesize audio.

    The model returns raw 16-bit PCM at 24 kHz mono; we wrap it in a WAV
    container so browsers can play it natively via an <audio> tag.

    Args:
        text:  The lesson summary (or any narration text).
        voice: Optional Gemini voice name override (e.g. "Kore", "Charon").
               Falls back to GEMINI_TTS_VOICE from config.

    Returns:
        WAV-encoded audio as raw bytes.

    Raises:
        RuntimeError: If the Gemini TTS call fails or returns empty audio.
    """
    chosen_voice = voice or GEMINI_TTS_VOICE
    client = _get_tts_client()

    # Build a natural narration prompt so the model knows the delivery style
    narration_prompt = (
        f"Read the following lesson summary clearly and at a comfortable pace, "
        f"as if explaining it to a student:\n\n{text}"
    )

    logger.info(
        "Calling Gemini TTS | model=%s | voice=%s | text_len=%d",
        GEMINI_TTS_MODEL,
        chosen_voice,
        len(text),
    )

    response = client.models.generate_content(
        model=GEMINI_TTS_MODEL,
        contents=narration_prompt,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=chosen_voice,
                    )
                )
            ),
        ),
    )

    # Extract raw PCM bytes from the response
    try:
        pcm_bytes: bytes = response.candidates[0].content.parts[0].inline_data.data
    except (IndexError, AttributeError) as exc:
        raise RuntimeError(
            f"Gemini TTS returned an unexpected response structure: {exc}"
        ) from exc

    if not pcm_bytes:
        raise RuntimeError("Gemini TTS returned empty audio data.")

    wav_bytes = _pcm_to_wav(pcm_bytes)
    logger.info("TTS synthesis complete | wav_size=%d bytes", len(wav_bytes))
    return wav_bytes
