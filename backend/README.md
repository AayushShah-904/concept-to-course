# Concept-to-Course · Backend

A FastAPI backend that uses Google Gemini to generate structured course content, audio narration, lesson images, and PDFs.

---

## Features

- **Course Generation via Gemini Flash**: Produces structured JSON containing lessons, sections, and quizzes.
- **TTS Audio Narration**: Uses Gemini TTS to generate high-quality narrations for each lesson, saved as **MP3** files.
- **Lesson Image Generation via Imagen**: Automatically generates visual aids for each lesson (free tiers fall back to a clean placeholder image).
- **PDF Export**: Export the entire course, including content and asset references, into a single downloadable PDF.
- **In-Memory Store**: Fast, light course storage for rapid prototyping and local development.
- **Static Asset Serving**: Serves generated audio and image assets directly via FastAPI.

---

## Architecture Overview

The backend acts as an orchestrator between the Gemini models and local persistence. Course text is generated first, followed by optional media generation.

```text
[ Client ] ──(POST /api/generate-course)──▶ [ FastAPI ]
                                               │
      ┌────────────────────────────────────────┴──────────────────────────────────┐
      ▼                                        ▼                                  ▼
[ Gemini Flash ]                         [ Gemini TTS ]                      [ Imagen API ]
 (Course JSON)                           (Audio -> MP3)                      (Lesson Image)
      │                                        │                                  │
      └──────────────▶ [ In-Memory Store ] ◀───┴──────────────────────────────────┘
                               │
                               ▼
                    [ /generated/courses/{id}/ ]
                    ├── audio/lesson_n.mp3
                    └── images/lesson_n.jpeg
```

- `POST /api/generate-course` calls Gemini text model to produce course JSON.
- Audio generation produces MP3 files stored under `generated/courses/{course_id}/audio/`.
- Image generation produces JPEG files stored under `generated/courses/{course_id}/images/`.
- Assets are served at `/static/courses/{course_id}/...`.
- PDF export compiles stored data and local assets into a downloadable document.

---

## 4. Prerequisites

**FFmpeg is REQUIRED** for converting Gemini TTS audio to MP3 format.

### FFmpeg Installation
Download from official source: [ffmpeg.org/download.html](https://ffmpeg.org/download.html)

#### Windows (Recommended)
1. **Option 1: Use Gyan.dev builds (most reliable)**
   - Go to [gyan.dev/ffmpeg/builds/](https://www.gyan.dev/ffmpeg/builds/)
   - Download `ffmpeg-release-essentials.zip`
   - Extract to `C:\ffmpeg\`
   - Add `C:\ffmpeg\bin` to your PATH (see instructions below)

2. **Option 2: Chocolatey (if installed)**
   ```powershell
   choco install ffmpeg
   ```

#### macOS
```bash
brew install ffmpeg
```

#### Linux (Ubuntu/Debian)
```bash
sudo apt update
sudo apt install ffmpeg
```

### Verify Installation
Run the following command in your terminal:
```bash
ffmpeg -version
```
If this fails, FFmpeg is not on your PATH.

---

### Add FFmpeg to PATH (Windows)
1. Download and extract FFmpeg to `C:\ffmpeg\` (or your preferred location).
2. Press **Win+R**, type `sysdm.cpl`, and press **Enter**.
3. Click the **Advanced** tab, then click **Environment Variables**.
4. Under **User variables**, find **Path** and click **Edit**.
5. Click **New** and add `C:\ffmpeg\bin` (adjust path if different).
6. Click **OK** on all dialogs.
7. Close and reopen your terminal/IDE, then verify with `ffmpeg -version`.

---

### Other Prerequisites
- **Python 3.11+**: [Download Python](https://www.python.org/downloads/)
- **Google Gemini API key**: [Get your key at Google AI Studio](https://aistudio.google.com/apikey).


---

## Project Setup

1. **Clone and Navigate**:
   ```bash
   cd concept-to-course/backend
   ```

2. **Virtual Environment**:
   - **Windows**:
     ```bash
     python -m venv .venv
     .venv\Scripts\activate
     ```
   - **macOS / Linux**:
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```

3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Environment Configuration**:
   Create a `.env` file in the `backend/` directory:
   ```bash
   cp .env.example .env
   ```

---

## Environment Variables

| Variable             | Default                        | Description                         |
|----------------------|--------------------------------|-------------------------------------|
| `GEMINI_API_KEY`     | *(required)*                   | Google Gemini API key               |
| `GEMINI_TEXT_MODEL`  | `gemini-2.5-flash`             | Model for course text generation    |
| `GEMINI_TTS_MODEL`   | `gemini-2.5-flash-preview-tts` | Model for TTS audio                 |
| `GEMINI_TTS_VOICE`   | `Kore`                         | Voice for narration                 |

### ready‑to‑copy `.env` example:
```env
GEMINI_API_KEY=your_api_key_here
GEMINI_TEXT_MODEL=gemini-2.5-flash
GEMINI_TTS_MODEL=gemini-2.5-flash-preview-tts
GEMINI_TTS_VOICE=Kore
```

---

## Running the Server

Launch the app from the `backend/` directory:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- **Base URL**: `http://127.0.0.1:8000`
- **Interactive Documentation**: `http://127.0.0.1:8000/docs`

---

## API Reference

| Method | Endpoint                                      | Description                          |
|--------|-----------------------------------------------|--------------------------------------|
| GET    | `/health`                                     | Health check                         |
| POST   | `/api/generate-course`                        | Generate a new course                |
| GET    | `/api/courses/{course_id}`                    | Get course by ID                     |
| GET    | `/api/courses/{course_id}/download-pdf`       | Download course PDF                  |
| POST   | `/api/courses/{course_id}/generate-audio`     | Generate audio for existing course   |
| POST   | `/api/courses/{course_id}/generate-images`    | Generate images for existing course  |

### `POST /api/generate-course`
**Request Body**:
```json
{
  "topic": "Python basics",
  "level": "beginner",
  "num_lessons": 2,
  "with_audio": true
}
```
- `topic`: The subject of the course.
- `level`: Target audience proficiency (beginner, intermediate, etc.).
- `num_lessons`: Number of lessons to generate (max 5).
- `with_audio`: Defaults to `true`. Set to `false` for faster local iteration.

**Response (Truncated)**:
```json
{
  "course": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "topic": "Python basics",
    "level": "beginner",
    "num_lessons": 2,
    "lessons": [
      {
        "title": "Introduction to Python",
        "summary": "...",
        "audio_info": "http://localhost:8000/static/courses/550.../audio/lesson_0.mp3",
        "image_info": "http://localhost:8000/static/courses/550.../images/lesson_0_abc.jpeg",
        "sections": [...],
        "quiz": [...]
      }
    ]
  }
}
```

### `GET /api/courses/{course_id}/download-pdf`
Returns a binary PDF stream representing the full course content.

### `POST /api/courses/{course_id}/generate-audio`
(Re-)generates audio for all lessons. Ideal if the course was created without audio or if you've changed the TTS voice settings.

### `POST /api/courses/{course_id}/generate-images`
Triggers Imagen generation for all lessons. These are stored locally and served as static files.

---

## Generated Files & Static Paths

```text
backend/
└── generated/
    └── courses/
        └── {course_id}/
            ├── audio/
            │   ├── lesson_0.mp3
            │   └── lesson_1.mp3
            └── images/
                ├── lesson_0_abc12345.jpeg
                └── lesson_1_def67890.jpeg
```

**URL Mapping**:
- `http://localhost:8000/static/courses/{course_id}/audio/lesson_0.mp3`
- `http://localhost:8000/static/courses/{course_id}/images/lesson_0_abc12345.jpeg`

---

## Audio Pipeline

Text is sent to **Gemini TTS**, which returns high-fidelity audio data. The backend uses `ffmpeg` (via `pydub`) to encode this into **MP3** format, ensuring it is ready for streaming in any modern browser using standard `<audio>` elements.

---

## Example Frontend Usage

```javascript
// Generate a course
const response = await fetch('/api/generate-course', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ topic: "FastAPI", level: "advanced" })
});
const { course } = await response.json();

// Render lesson audio
// <audio controls src="${course.lessons[0].audio_info}"></audio>
```

---

## Running Tests

```bash
pytest tests/ -v
```
- **Unit tests**: Cover schemas and internal logic with no network activity.
- **Integration tests**: Call real Gemini/Imagen endpoints (requires `GEMINI_API_KEY`).

---

## Production Considerations

- **Persistence**: Replace the in-memory store in `app/store.py` with a robust DB like PostgreSQL.
- **Cloud Storage**: In production, move assets from local `generated/` storage to S3 or Google Cloud Storage.
- **Security**: Always use a secrets manager for `GEMINI_API_KEY` and run the app behind a reverse proxy (e.g., Nginx) with HTTPS.
- **Observability**: Add structured logging and monitoring for AI latency and API quotas.

---

## License & Acknowledgements

- **License**: MIT
- **Powered by**: [Google Gemini](https://deepmind.google/technologies/gemini/) and Imagen.