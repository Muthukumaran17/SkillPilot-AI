# SkillPilot AI — System Architecture

## 1. Overview

**SkillPilot AI** is an adaptive personal learning agent built for college students preparing for campus placements (Vlinder AI Agent Hackathon — Track 2: Sidekick). Its core architectural goal is **cross-session adaptation**: demonstrating measurably different, personalized behavior by Session 5 compared to Session 1 using persisted student memories, performance telemetry, and explicit feedback.

## 2. High-Level Architecture

```text
+-------------------------------------------------------------------+
|                   Frontend (React + TypeScript)                   |
|  Vite + Tailwind CSS + Lucide React + Recharts                    |
|  - Dashboard Shell & Navigation                                   |
|  - Health / Telemetry Status                                      |
|  - Future: Roadmap, Practice Arena, Memory & Adaptation Views     |
+---------------------------------+---------------------------------+
                                  | HTTP/JSON (CORS configured)
                                  v
+-------------------------------------------------------------------+
|                    Backend API (FastAPI + Pydantic)               |
|  - /api/health (Application + MySQL readiness)                    |
|  - Future: /api/sessions, /api/roadmap, /api/practice, /api/memory|
+---------------------------------+---------------------------------+
                                  |
          +-----------------------+-----------------------+
          v                                               v
+-----------------------------------+   +---------------------------+
|     Multi-Agent Core (Phase 2+)   |   |   Configurable LLM Layer  |
|  - Main Agent Orchestrator        |   |  - Amazon Nova Lite       |
|  - Planning Agent                 |   |  - OpenAI-compatible API  |
|  - Learning Agent                 |   |  - Deterministic Fallback |
|  - Memory Manager                 |   +---------------------------+
|  - Feedback & Adaptation Engine   |
+-----------------+-----------------+
                  |
                  v
+-----------------------------------+
|     MySQL (skillpilot_db)         |
|  - Student profiles & goals       |
|  - Roadmaps & topic mastery       |
|  - Question attempts & feedback   |
|  - Cross-session agent memory     |
+-----------------------------------+
```

## 3. Component Responsibilities

### Frontend (`frontend/src/`)
- **`layouts/`**: Responsive dark-navy SaaS dashboard shell with sidebar navigation and backend connectivity indicators.
- **`services/`**: Typed API client boundary reading `VITE_API_BASE_URL` (never exposing backend secrets).
- **`types/`**: Shared TypeScript contracts aligned with Pydantic response schemas.
- **`components/`, `pages/`, `hooks/`, `utils/`**: Reserved modular layers for roadmap visualization (Recharts), practice workflows, and memory inspection in upcoming phases.

### Backend (`backend/app/`)
- **`core/`**: Environment-backed `Settings` (`backend/.env`), CORS origins, and SQLAlchemy connection URL builder.
- **`database/`**: SQLAlchemy engine (`mysql+pymysql`), session lifecycle (`get_db`), and safe health-check probe (`SELECT 1`).
- **`api/` & `schemas/`**: Versioned `/api` FastAPI routes and strict Pydantic validation models.
- **`agents/`**:
  - **Main Agent Orchestrator**: Routes user goals, diagnostic checks, practice sessions, and adaptation updates across specialized agents.
  - **Planning Agent**: Generates and adjusts personalized placement preparation roadmaps across aptitude, DSA, and core CS topics.
  - **Learning Agent**: Generates calibrated questions, hints, and explanations tailored to student mastery and preferred style.
- **`memory/`**:
  - **Memory Manager**: Persists and retrieves episodic session summaries, topic strengths/weaknesses, and learning preferences in MySQL.
- **`evaluation/`**:
  - **Feedback and Adaptation Engine**: Evaluates student answers, tracks accuracy/confidence trends, ingests explicit student feedback, and updates adaptation policies (difficulty, hint depth, pacing) across sessions.
- **`services/`**: Configurable LLM adapter supporting Amazon Nova Lite, OpenAI-compatible endpoints, or deterministic offline fallback mode when no API key is configured.

## 4. Security & Configuration Boundaries

- All secrets (`DB_PASSWORD`, `LLM_API_KEY`, AWS credentials) live strictly in `backend/.env`, which is ignored by Git.
- Frontend reads only public `VITE_*` configuration (`VITE_API_BASE_URL`).
- Database errors are caught inside `check_database_health()` and reported via `/api/health` without exposing credentials or crashing the API process.
