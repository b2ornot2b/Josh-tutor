# Josh Tutor — AGENTS.md

## Project Overview
A kiosk-mode web application for an 8th-grade CBSE student (The King's School, Goa) that acts as a complete AI-powered tutor. It ingests CBSE 8th-grade textbook PDFs and leverages a local LLM to generate explanations, multimedia, interactive quizzes, and mini-apps per concept.

## Hardware & Network Architecture

```
┌─────────────────────────────────────────────────────────┐
│  Raspberry Pi (Linux Kiosk)                             │
│  ┌─────────────────────────────────────────────────┐    │
│  │  Chromium / Firefox (Kiosk Mode)                │    │
│  │  └─> Fullscreen Web App                         │    │
│  └─────────────────────────────────────────────────┘    │
│                    ▲                                    │
│                    │ HTTP(S)                             │
│                    ▼                                    │
│  Mac Studio M3 Ultra (b2studio.tail2e8f81.ts.net)       │
│  ├─ FastAPI Backend (Python)                            │
│  ├─ Vector DB (ChromaDB / FAISS)                        │
│  ├─ PDF Ingestion Pipeline                              │
│  ├─ Mini-App Generation Engine                          │
│  ├─ Media Generation Calls                              │
│  └─ LLM Client -> omlx @ :8001                          │
└─────────────────────────────────────────────────────────┘
```

### Hardware Specs
- **Kiosk Client:** Raspberry Pi (Model TBD — see Open Questions)
- **AI Server:** Mac Studio M3 Ultra, 256GB RAM
- **Network:** Tailscale VPN
- **LLM Endpoint:** `https://b2studio.tail2e8f81.ts.net:8001/v1` (OpenAI-compatible, see `llm.yaml`)
- **Default Model:** `gemma-4-31b-it-8bit`
- **Target Student:** 8th Grade, CBSE Board, The King's School, Goa

## Key Design Decisions

1. **Thin Client Architecture:** The Raspberry Pi acts purely as a kiosk browser. All backend, AI inference, PDF processing, and storage run on the Mac Studio. This minimizes Pi load and maximizes responsiveness.
2. **Python FastAPI Backend:** Chosen for excellent async support, AI ecosystem, and PDF/text processing libraries.
3. **Vector Database:** Textbook content is chunked, embedded, and stored (ChromaDB recommended for simplicity) to enable accurate, context-aware retrieval-augmented generation (RAG).
4. **CBSE 8th Grade Focus:** Curriculum-aligned content generation. Subjects TBD (see Open Questions).

## Tech Stack

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| Frontend | React + Tailwind CSS | Component-based UI, kiosk-optimized (large touch targets, distraction-free) |
| Backend | Python + FastAPI | Async, AI-native ecosystem, excellent PDF libraries |
| PDF Parsing | PyMuPDF (`fitz`) + pdfplumber | Robust text and layout extraction |
| Vector DB | ChromaDB | File-based, lightweight, no external DB server needed |
| LLM Client | `openai` Python lib | OpenAI-compatible omlx endpoint (`llm.yaml`) |
| Image Gen | Stable Diffusion / Flux API | Mac Studio can handle on-device generation |
| TTS | edge-tts or pyttsx3 | Lightweight, works offline |
| Deployment | Uvicorn + systemd | Mac Studio runs backend as a persistent service |

## Project Structure

```
josh-tutor/
├── AGENTS.md                 # This file
├── backend/                  # FastAPI Python backend
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py           # FastAPI app entry point
│   │   ├── config.py         # Settings & env vars
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── chat.py       # Chat/Q&A endpoints
│   │   │   ├── lessons.py    # Lesson plan generation
│   │   │   ├── quizzes.py    # Quiz generation & grading
│   │   │   ├── media.py      # Image/TTS generation
│   │   │   └── pdf.py        # PDF upload & ingestion
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── llm.py        # LLM client wrapper
│   │   │   ├── rag.py        # Retrieval-augmented generation
│   │   │   ├── pdf_parser.py # PDF text extraction
│   │   │   ├── lesson_gen.py # Lesson plan builder
│   │   │   ├── quiz_gen.py   # Quiz/flashcard generator
│   │   │   ├── miniapp_gen.py# Interactive mini-app generator
│   │   │   └── media_gen.py  # Image & TTS generation
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── schemas.py    # Pydantic models
│   │   └── utils/
│   │       └── helpers.py
│   ├── data/
│   │   ├── pdfs/             # Uploaded textbook PDFs
│   │   └── chroma_db/        # Vector database persistence
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                 # React web app
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
└── scripts/
    ├── setup.sh              # One-time setup script
    ├── start.sh              # Start backend + frontend
    └── kiosk.sh              # Raspberry Pi kiosk launcher
```

## Feature Roadmap

### Phase 1: Foundation
- [ ] PDF upload & ingestion pipeline
- [ ] Vector database setup with chunking + embeddings
- [ ] Basic chat interface with context-aware Q&A (RAG)
- [ ] CBSE 8th syllabus navigation structure
- [ ] Connection to `b2studio.local:8000` LLM endpoint

### Phase 2: Teacher Experience
- [ ] Auto-generated lesson plans per chapter/topic
- [ ] Interactive quizzes (MCQ, fill-in-the-blanks, true/false)
- [ ] Step-by-step math solver with working shown
- [ ] Flashcards & spaced repetition
- [ ] Progress tracking per subject/chapter

### Phase 3: Multimedia & Mini-Apps
- [ ] AI-generated diagrams/images for concepts
- [ ] Text-to-speech narration of explanations
- [ ] Generated HTML/JS mini-apps:
  - Interactive simulations (physics, chemistry)
  - Drag-and-drop labeling diagrams
  - Step-by-step interactive problem solvers
  - Simple coding exercises
- [ ] Concept explainer videos (AI-generated slideshows)

### Phase 4: Polish & Scale
- [ ] Gamification (points, badges, streaks)
- [ ] Parent dashboard (progress reports, time spent)
- [ ] Offline caching on Pi for resilience
- [ ] Voice input for questions
- [ ] Multi-subject support expansion

## LLM Configuration

All LLM connection details are centralized in `llm.yaml` at the project root:

- **Endpoint:** `https://b2studio.tail2e8f81.ts.net:8001/v1` (Tailscale HTTPS)
- **Model:** `gemma-4-31b-it-8bit`
- **API Format:** OpenAI-compatible (`/v1/chat/completions`), streaming supported
- **Alternate endpoints** exist for local development contexts (see `llm.yaml`)

See [`docs/llm.md`](docs/llm.md) for usage examples in Python, Node.js, and curl.

## Environment Configuration

The backend uses environment variables (loaded from `.env` or system env):

| Variable | Description | Example |
|----------|-------------|---------|
| `LLM_BASE_URL` | LLM API base URL | `https://b2studio.tail2e8f81.ts.net:8001/v1` |
| `LLM_API_KEY` | API key for omlx gate | `123qwe123` |
| `LLM_MODEL` | Model name to use | `gemma-4-31b-it-8bit` |
| `VECTOR_DB_PATH` | ChromaDB persistence dir | `./data/chroma_db` |
| `PDF_STORAGE_PATH` | Uploaded PDF directory | `./data/pdfs` |
| `EMBEDDING_MODEL` | Sentence transformer model | `all-MiniLM-L6-v2` |
| `FRONTEND_URL` | CORS allowed origin | `http://localhost:5173` |
| `PORT` | Backend server port | `8001` |

## Open Questions

These must be resolved to proceed with implementation:

1. ✅ **LLM API Format:** Resolved — omlx running OpenAI-compatible API (`/v1/chat/completions`) on `https://b2studio.tail2e8f81.ts.net:8001/v1`. See `llm.yaml` and `docs/llm.md`.
2. **Raspberry Pi Model:** Which Pi model is being used (Pi 4, Pi 5, Pi 400)? This confirms the thin-client approach is optimal.
3. **Subjects Scope:** Should the tutor cover all CBSE 8th-grade subjects (Math, Science, SST, English, Hindi, Computer Science) or focus on specific subjects?
4. **Backend Host Confirmation:** Should the FastAPI backend run on the Mac Studio (recommended) or on the Pi?
5. **Multimedia Priority:** Please rank by importance for Phase 2/3:
   - AI-generated images/diagrams
   - Text-to-speech narration
   - Interactive quizzes
   - Step-by-step math solver
   - Simulations / interactive mini-apps
6. **Kiosk Browser:** Will Chromium be used in kiosk mode, or is there a browser preference?

## Development Conventions

- **Code Style:** Python uses PEP 8. JavaScript/React uses Airbnb style (or standard Prettier).
- **Commits:** Feature-branch workflow. Commit messages in present tense (e.g., "Add PDF ingestion endpoint").
- **Testing:** Add tests for all backend routers and services. Frontend uses Vitest + React Testing Library.
- **Documentation:** Update `AGENTS.md` when architecture or conventions change.
- **Security:** No secrets in code. Use `.env` files (gitignored). Validate all file uploads (PDF only, size limits).

## Quick Start (To Be Implemented)

```bash
# 1. Clone repo
cd josh-tutor

# 2. Setup backend
python -m venv backend/venv
source backend/venv/bin/activate
pip install -r backend/requirements.txt

# 3. Setup frontend
cd frontend
npm install

# 4. Configure environment
cp backend/.env.example backend/.env
# Edit backend/.env with your LLM endpoint details

# 5. Run development
# Terminal 1 - Backend
uvicorn backend.app.main:app --reload --port 8001

# Terminal 2 - Frontend
npm run dev
```

## Notes
- The Mac Studio's 256GB RAM allows running large models and potentially multiple services (LLM + image gen + TTS) simultaneously.
- Tailscale ensures secure access without port forwarding.
- The Pi kiosk should auto-boot into browser fullscreen mode. See `scripts/kiosk.sh` for setup.

