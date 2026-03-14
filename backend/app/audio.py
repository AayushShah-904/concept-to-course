"""
audio.py – Gemini TTS narration synthesis.

Exposes:
    synthesize_lesson_narration(text, voice) -> bytes
        Calls the Gemini TTS model and returns MP3 bytes.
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
# Shared Gemini TTS client
# ---------------------------------------------------------------------------
_tts_client: genai.Client | None = None


def _get_tts_client() -> genai.Client:
    global _tts_client
    if _tts_client is None:
        _tts_client = genai.Client(api_key=GEMINI_API_KEY)
    return _tts_client


# ---------------------------------------------------------------------------
# Audio format helpers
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


def _pcm_to_mp3(pcm_bytes: bytes, channels: int = 1, rate: int = 24000, sample_width: int = 2) -> bytes:
    """Convert raw PCM bytes to MP3 using pydub. Falls back to WAV if pydub unavailable."""
    try:
        from pydub import AudioSegment
    except ImportError:
        logger.warning("pydub not installed — falling back to WAV format.")
        return _pcm_to_wav(pcm_bytes, channels, rate, sample_width)

    audio_segment = AudioSegment(
        data=pcm_bytes,
        sample_width=sample_width,
        frame_rate=rate,
        channels=channels,
    )
    mp3_io = io.BytesIO()
    audio_segment.export(mp3_io, format="mp3", bitrate="128k")
    mp3_io.seek(0)
    return mp3_io.read()


# ---------------------------------------------------------------------------
# Public async interface
# ---------------------------------------------------------------------------

async def synthesize_lesson_narration(text: str, voice: str | None = None) -> bytes:
    """
    Synthesise lesson text to speech using the Gemini TTS model.

    Args:
        text:  The lesson text to narrate.
        voice: Optional Gemini voice name override (e.g. "Kore", "Charon").
               Falls back to GEMINI_TTS_VOICE from config.

    Returns:
        MP3-encoded audio as raw bytes.

    Raises:
        RuntimeError: If the Gemini TTS call fails or returns empty audio.
    """
    chosen_voice = voice or GEMINI_TTS_VOICE
    client = _get_tts_client()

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

    response = await client.aio.models.generate_content(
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

    try:
        pcm_bytes: bytes = response.candidates[0].content.parts[0].inline_data.data
    except (IndexError, AttributeError) as exc:
        raise RuntimeError(
            f"Gemini TTS returned an unexpected response structure: {exc}"
        ) from exc

    if not pcm_bytes:
        raise RuntimeError("Gemini TTS returned empty audio data.")

    mp3_bytes = _pcm_to_mp3(pcm_bytes)
    logger.info("TTS synthesis complete | mp3_size=%d bytes", len(mp3_bytes))
    return mp3_bytes