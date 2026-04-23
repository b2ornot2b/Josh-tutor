# Josh Tutor

AI-powered kiosk tutor for an 8th-grade CBSE student, running on a Raspberry Pi with a local Gemma LLM hosted on a Mac Studio M3 Ultra.

## Overview
- **Client:** Raspberry Pi running a kiosk browser (thin client)
- **Backend:** Python FastAPI serving the web app, PDF ingestion, vector DB, and LLM proxy
- **AI Server:** Mac Studio M3 Ultra (`b2studio.local:8000`) running omlx + Gemma
- **Network:** Tailscale VPN

## Architecture
See [AGENTS.md](AGENTS.md) for full design decisions, tech stack, feature roadmap, open questions, and development conventions.

## Quick Start
See [AGENTS.md § Quick Start](AGENTS.md#quick-start-to-be-implemented) for setup instructions once implemented.

## Project Structure
```
josh-tutor/
├── AGENTS.md
├── backend/         # FastAPI backend
├── frontend/        # React web app
└── scripts/         # Setup & kiosk launcher scripts
```

_(created 2026-04-23)_
