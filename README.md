# SkillPilot AI

> **Multi-Agent Adaptive Personal Learning Platform** · Local-First AI with **Ollama (`qwen2.5:1.5b`)**, **FastAPI**, **React**, and **MySQL**

SkillPilot AI is a persistent, MySQL-backed adaptive learning platform designed to help college students prepare for technical interviews and campus placements. Unlike stateless chatbots, SkillPilot AI coordinates five specialized agents, persistent cross-session student memory, a Python-controlled adaptive difficulty engine, and transparent execution logs so later learning sessions adapt measurably from earlier attempts and feedback.

---

## Problem Statement

Students preparing for campus placements often practice with static question banks or generic chatbots that:
- Forget weak topics, past mistakes, and preferred explanation styles across sessions.
- Oscillate question difficulty randomly instead of tracking real accuracy and mistake patterns per subject and topic.
- Mix unrelated subjects (for example, letting SQL attempts distort Quantitative Aptitude mastery).
- Rely on paid external cloud APIs that add billing cost, rate limits, and unnecessary privacy exposure.

SkillPilot AI solves this with a **five-agent learning architecture**, **student-scoped MySQL persistence**, a **deterministic Python adaptive difficulty engine**, and **zero-cost local inference via Ollama (`qwen2.5:1.5b`)** paired with a strictly labeled deterministic fallback mode.

---

## Key Features

- **Natural Conversational Tutoring & CS Explanations**: Answers greetings, placement guidance, and follow-up questions across SQL, Python, Java, C++, OOP, and aptitude while retaining turn context.
- **Multi-Agent Orchestration**: Routes each request via `MainOrchestrator` with real backend tools and readable **Agent Activity** execution traces.
- **Personalized Study Roadmaps**: Breaks goals into structured, database-persisted roadmap tasks across core placement pillars.
- **Topic-Strict, Non-Repetitive Question Generation**: Supports Multiple-Choice, Numerical, and Coding questions; validates subject/topic/difficulty on the server; hides `correct_answer` until submission; and avoids duplicate questions within a session.
- **Server-Side Answer Evaluation & Explanation Review**: Grades student attempts in MySQL, tracks `response_time_seconds`, `hints_used`, and `subtopic`, updates `TopicMastery`, and supports step-by-step `"Explain my answer"` review.
- **Session 1 vs Session 5 Comparison**: Displays real database-backed progression across sessions, feedback, retrieved memories, mastery changes, and adapted strategies.
- **Provider & Database Health Transparency**: Live sidebar **System Link** and **Settings** page display independent MySQL connectivity, Ollama service reachability, `qwen2.5:1.5b` model availability, live generation verification, and explicit `Deterministic Fallback` status whenever active.

---

## Five-Agent Architecture

1. **`ConversationAgent`** — Handles natural greetings, open-ended CS/aptitude explanations (SQL, Python, Java, C++, OOP, placement prep), and multi-turn follow-ups using plain-text generation (`use_json_format=False`) grounded in retrieved student profile, mastery, and recent history.
2. **`PlanningAgent`** — Analyzes student learning goals, weak topics, and daily study time to build structured placement preparation roadmaps persisted to `roadmap_items` in MySQL.
3. **`LearningAgent`** — Selects calibrated practice questions (Aptitude, Logical Reasoning, Verbal Ability, Programming/SQL) matching exact subject, topic, and Python-determined difficulty without cross-topic substitution.
4. **`AssessmentAgent`** — Retrieves the stored question on the server, evaluates student answers, persists `question_attempts`, recalculates `topic_masteries` (`weak` / `developing` / `strong`), writes concise strength/weakness memories, and explains solutions/mistakes on demand.
5. **`AdaptationAgent`** — Analyzes historical performance, topic mastery, retrieved `agent_memories`, and student `user_feedback` to adjust topic priorities, explanation style, and target difficulty with an explicit written rationale.

---

## Adaptive Learning Workflow

1. **Context & Memory Retrieval**: Every request loads the student's profile, active/recent `learning_sessions`, subject-scoped `topic_masteries`, `question_attempts`, `user_feedback`, and relevance-ranked `agent_memories`.
2. **Python-Locked Difficulty Calculation**: `compute_adaptive_difficulty()` independently determines `easy` / `medium` / `hard` using persisted MySQL performance (with anti-oscillation guards: never shifts on a single answer; scales up on sustained strong accuracy, scales down after repeated errors, maintains on mixed attempts).
3. **Topic & Subject Isolation**: Quantitative Aptitude (`Time and Work`, `Percentages`) and Technical/CS topics (`SQL`, `Python`, `Java`, `C++`) are tracked and mastered separately; cross-student access checks prevent reading or mutating another student's sessions or attempts.
4. **Transparent Model Output Validation**: Structured agent outputs are validated with Pydantic schemas (at most one concise JSON retry if needed); if Ollama is unavailable or malformed JSON persists, execution safely falls back to the deterministic engine and explicitly marks `used_fallback: true` without mislabeling fallback output as LLM output.

---

## Technology Stack

- **Frontend:** React 18, Vite 6, TypeScript, Tailwind CSS 4, Lucide React, Recharts
- **Backend:** Python 3.10, FastAPI, Uvicorn, SQLAlchemy 2, Pydantic v2, `httpx`
- **Database:** MySQL 8.0 (`skillpilot_db` via `mysql+pymysql`)
- **Local AI Runtime:** Ollama (`http://127.0.0.1:11434`) running **`qwen2.5:1.5b` ONLY** (`₹0` external API usage) + Deterministic Fallback

---

## Project Folder Structure

```text
SkillPilot-AI/
├── backend/
│   ├── .env.example                 # Placeholder backend environment config
│   ├── .gitignore
│   ├── package.json                 # Independent `npm run dev` Uvicorn launcher
│   ├── requirements.txt             # Python backend dependencies
│   ├── app/
│   │   ├── main.py                  # FastAPI entrypoint, CORS, exception handlers
│   │   ├── core/config.py           # Environment settings loader
│   │   ├── database/
│   │   │   ├── session.py           # mysql+pymysql engine & session management
│   │   │   └── init_db.py           # Non-destructive 9-table schema verification
│   │   ├── models/                  # SQLAlchemy ORM models (9 MySQL tables)
│   │   ├── schemas/                 # Pydantic v2 API & agent contracts
│   │   ├── api/                     # Health, CRUD endpoints, and /api/agent/*
│   │   ├── services/
│   │   │   ├── llm_provider.py      # Ollama (qwen2.5:1.5b) + Deterministic Fallback
│   │   │   └── *_service.py         # Student, roadmap, mastery, session, attempt, memory, feedback CRUD
│   │   ├── agents/
│   │   │   ├── orchestrator.py      # Intent classification & MainOrchestrator
│   │   │   ├── conversation_agent.py
│   │   │   ├── planning_agent.py
│   │   │   ├── learning_agent.py
│   │   │   ├── assessment_agent.py
│   │   │   ├── adaptation_agent.py
│   │   │   └── tools.py             # Reusable student-scoped agent tools
│   │   ├── evaluation/              # Validated fallback question bank & evaluator
│   │   └── memory/                  # Persistent memory retrieval & scoring
│   └── tests/                       # Pytest unit, integration, Ollama & MySQL E2E suites
├── frontend/
│   ├── .env.example                 # Placeholder VITE_API_BASE_URL config
│   ├── package.json
│   ├── vite.config.ts
│   ├── vitest.config.ts
│   └── src/
│       ├── api/                     # Centralized HTTP client & typed API modules
│       ├── components/              # ConfirmDialog, EmptyState, FeedbackBanner, LoadingSkeleton
│       ├── hooks/                   # Workspace & student persistence hook
│       ├── layouts/                 # Responsive SaaS DashboardLayout + System Link
│       ├── pages/                   # Dashboard, Profile, Assistant, Roadmap, Mastery, Sessions, Attempts, Memory, Feedback, Comparison, Settings
│       ├── services/                # Health monitoring service
│       ├── types/
│       ├── utils/
│       └── test/                    # Vitest API & UI integration tests
├── docs/
│   ├── api.md                       # REST & Multi-Agent endpoint reference
│   ├── architecture.md              # Detailed architecture & security notes
│   └── hackathon-demo.md            # Reproducible walkthrough guide
├── .gitignore
└── README.md
```

---

## Installation Requirements

- **Python**: 3.10+
- **Node.js & npm**: Node.js 18+ (for Vite frontend and independent `npm run dev` scripts)
- **MySQL Server**: 8.0+
- **Ollama**: Local installation with `qwen2.5:1.5b` pulled

---

## Setup Instructions

### 1. MySQL Database Setup (Using Placeholders)

1. Start your local MySQL server (e.g., on Windows PowerShell):
   ```powershell
   Start-Service MySQL80
   ```
2. Create the `skillpilot_db` schema:
   ```sql
   CREATE DATABASE IF NOT EXISTS skillpilot_db;
   ```

### 2. Ollama Local AI Setup (`qwen2.5:1.5b`)

1. Start the local Ollama daemon:
   ```powershell
   ollama serve
   ```
2. Pull the required local model (only ~1 GB, zero external API cost):
   ```powershell
   ollama pull qwen2.5:1.5b
   ```
3. Verify Ollama sees `qwen2.5:1.5b`:
   ```powershell
   Invoke-RestMethod http://127.0.0.1:11434/api/tags
   ```

### 3. Backend Setup & Environment Configuration

1. Copy `backend/.env.example` to `backend/.env`:
   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```
2. Edit `backend/.env` with your local MySQL password (never commit `.env`):
   ```ini
   APP_NAME=SkillPilot AI
   APP_VERSION=0.1.0
   ENVIRONMENT=development
   DEBUG=true
   API_PREFIX=/api

   CORS_ORIGINS=http://127.0.0.1:5174,http://localhost:5174,http://127.0.0.1:5173,http://localhost:5173

   DB_HOST=127.0.0.1
   DB_PORT=3306
   DB_USER=root
   DB_PASSWORD=your_mysql_password_here
   DB_NAME=skillpilot_db

   LLM_PROVIDER=ollama
   OLLAMA_BASE_URL=http://127.0.0.1:11434
   OLLAMA_MODEL=qwen2.5:1.5b
   OLLAMA_TIMEOUT_SECONDS=120
   ```
3. Create and populate the virtual environment inside `backend/.venv` and initialize/verify all 9 MySQL tables:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\pip.exe install -r requirements.txt
   .\.venv\Scripts\python.exe -m app.database.init_db
   ```

### 4. Frontend Setup

1. Copy `frontend/.env.example` to `frontend/.env`:
   ```powershell
   Copy-Item frontend\.env.example frontend\.env
   ```
   (`frontend/.env.example` sets `VITE_API_BASE_URL=http://127.0.0.1:8000`)
2. Install frontend dependencies:
   ```powershell
   cd frontend
   npm install
   ```

---

## How to Run the Application

Start the backend and frontend independently in separate terminals:

**Terminal 1 — Backend (`http://127.0.0.1:8000`)**
```powershell
cd backend
npm run dev
```

**Terminal 2 — Frontend (`http://127.0.0.1:5173`)**
```powershell
cd frontend
npm run dev
```

* **Web App:** `http://127.0.0.1:5173`
* **FastAPI OpenAPI Docs:** `http://127.0.0.1:8000/docs`
* **Health Endpoints:** `GET /api/health`, `GET /api/health/db`, `POST /api/health/llm/test`

---

## Testing Instructions

### Backend Tests (`pytest`)
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### Frontend Tests (`Vitest`) & Production Build
```powershell
cd frontend
npm test
npm run build
```

---

## Important Limitations & Troubleshooting

### Known Limitations
- **Authentication:** Student data isolation and ownership checks are enforced in backend queries, and an optional `X-Authenticated-Student-Id` guard exists, but full user authentication (login, password hashing, and JWT/session tokens) is **not yet implemented** and is required prior to multi-user public deployment.
- **CPU Inference Latency & Small-Model Structured JSON Variance:** Running `qwen2.5:1.5b` on CPU can take several seconds per response, and complex multi-item structured JSON responses (e.g., roadmaps) may occasionally fall back cleanly to the deterministic engine if malformed JSON persists after the single corrective retry.

### Troubleshooting
- **Ollama shows unavailable in Settings / System Link:** Run `ollama serve`, confirm `qwen2.5:1.5b` appears in `http://127.0.0.1:11434/api/tags`, and click **Test Qwen Connection** on the Settings page. If Ollama is stopped, the app remains usable in clearly labeled `Deterministic Fallback` mode.
- **MySQL `503 Service Unavailable`:** Confirm `MySQL80` is running, `skillpilot_db` exists, and `backend/.env` has matching credentials.
- **Port `8000` or `5173` conflict / IPv6 `localhost` mismatch on Windows:** Open `http://127.0.0.1:5173` directly instead of `localhost:5173` and verify `frontend/.env` uses `http://127.0.0.1:8000`.
- **PowerShell script execution policy error on `Activate.ps1`:** Invoke `.\.venv\Scripts\python.exe`, `.\.venv\Scripts\pytest.exe`, or `npm run dev` inside `backend/` directly without calling `Activate.ps1`.
