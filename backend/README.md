# concept-to-course · Backend

A FastAPI backend that uses **Google Gemini Flash** to generate structured course outlines as JSON, with **Gemini TTS-powered audio narration** for each lesson.

---

## Prerequisites

- Python 3.11+
- A valid **Google Gemini API key** ([Get one here](https://aistudio.google.com/app/apikey))
- *(Optional)* A Google Cloud Storage bucket for persisting audio files

---

## Quick Start

### 1 – Create & activate a virtual environment

```bash
cd backend

# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python -m venv .venv
source .venv/bin/activate
```

### 2 – Install dependencies

```bash
pip install -r requirements.txt
```

### 3 – Configure environment variables

Create a `.env` file in `backend/`:

```env
GEMINI_API_KEY=your_api_key_here

# Optional overrides
# GEMINI_TEXT_MODEL=gemini-2.5-flash
# GEMINI_TTS_MODEL=gemini-2.5-flash-preview-tts
# GEMINI_TTS_VOICE=Kore

# Google Cloud Storage (omit to use in-memory data-URL fallback)
# GCS_BUCKET_NAME=your-gcs-bucket-name
# GCS_KEY_FILE=/path/to/service-account.json
```

### 4 – Run the server

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

API: **http://localhost:8000** | Docs: **http://localhost:8000/docs**

---

## API Endpoints

### `GET /health`

```json
{ "status": "ok" }
```

---

### `POST /api/generate-course`

Generates a course outline. When `with_audio` is `true` (default), each lesson is narrated via Gemini TTS and the audio URL is embedded in the response.

**Request body:**

```json
{
  "topic": "Python basics",
  "level": "beginner",
  "num_lessons": 2,
  "with_audio": true
}
```

Set `"with_audio": false` to skip TTS for faster local development.

**Response (truncated):**

```json
{
  "course": {
    "id": "a1b2c3d4-...",
    "topic": "Python basics",
    "level": "beginner",
    "num_lessons": 2,
    "narration_url": null,
    "lessons": [
      {
        "title": "Introduction to Python",
        "summary": "...",
        "audio_url": "data:audio/wav;base64,...",
        "sections": [...],
        "quiz": [...]
      }
    ]
  }
}
```

**Frontend usage:**

```html
<!-- Play lesson narration directly from audio_url -->
<audio controls src="{{ lesson.audio_url }}"></audio>
```

`audio_url` is either:
- A **GCS public URL** (e.g. `https://storage.googleapis.com/…`) when `GCS_BUCKET_NAME` is configured.
- A **`data:audio/wav;base64,…`** inline URL when no GCS bucket is set (works in `<audio>` without any server request).

---

### `GET /api/courses/{course_id}`

Retrieve a previously generated course by ID (stored in-memory).

```json
{
  "id": "a1b2c3d4-...",
  "topic": "Python basics",
  "lessons": [
    { "title": "...", "audio_url": "...", ... }
  ]
}
```

---

### `POST /api/courses/{course_id}/generate-audio`

(Re-)generate TTS audio for all lessons in an existing course. Useful when:
- The course was created with `with_audio=false`.
- You want to apply a different voice or re-run after TTS failures.

Returns the updated `Course` object.

---

## Audio Architecture

```
POST /api/generate-course (with_audio=true)
  └─► Gemini Flash → course JSON
  └─► for each lesson:
        └─► app/audio.py: synthesize_lesson_narration(summary)
              └─► gemini-2.5-flash-preview-tts → raw PCM bytes
              └─► wraps PCM in WAV container (wave stdlib)
        └─► app/storage.py: save_audio_bytes(course_id, lesson_idx, bytes)
              ├─ GCS_BUCKET_NAME set  → upload to GCS, return public URL
              └─ no bucket            → base64 data-URL (in-memory)
  └─► lesson.audio_url = returned URL
  └─► course saved to app/store.py in-memory dict
```

---

## Running Tests

```bash
# From backend/ with venv active
pytest tests/ -v
```

- **Unit tests** (`test_audio_schema.py`) validate schema fields with no network I/O.
- **Integration tests** make real Gemini API calls — ensure `GEMINI_API_KEY` is set.

---

## Environment Variables Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `GEMINI_API_KEY` | *(required)* | Google Gemini API key |
| `GEMINI_TEXT_MODEL` | `gemini-2.5-flash` | Model for course text generation |
| `GEMINI_TTS_MODEL` | `gemini-2.5-flash-preview-tts` | Gemini TTS model |
| `GEMINI_TTS_VOICE` | `Kore` | Voice name for narration |
| `GCS_BUCKET_NAME` | `""` | GCS bucket for audio storage (optional) |
| `GCS_KEY_FILE` | `""` | Path to service-account JSON (optional; uses ADC if unset) |
