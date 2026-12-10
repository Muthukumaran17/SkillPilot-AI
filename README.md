# SkillPilot AI — Adaptive Personal Learning Agent

> **Vlinder AI Agent Hackathon · Track 2: Sidekick**

SkillPilot AI is an intelligent, memory-driven learning companion designed to help college students prepare for campus placements. Across repeated sessions, it assesses knowledge, builds personalized roadmaps, evaluates aptitude and coding answers, tracks weak and strong topics, and adapts its teaching strategy based on stored memory and user feedback.

---

## Tech Stack

- **Frontend:** React, Vite, TypeScript, Tailwind CSS, Lucide React, Recharts
- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic
- **Database:** MySQL (`skillpilot_db`)
- **AI Layer:** Configurable LLM integration (Amazon Nova Lite / OpenAI-compatible / deterministic fallback mode)

---

## Project Structure

```text
SkillPilot-AI/
├── frontend/               # React + Vite + TypeScript + Tailwind CSS app
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── types/
│   │   ├── utils/
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── public/
│   ├── package.json
│   └── vite.config.ts
├── backend/                # FastAPI + SQLAlchemy backend
│   ├── app/
│   │   ├── agents/
│   │   ├── api/
│   │   ├── core/
│   │   ├── database/
│   │   ├── evaluation/
│   │   ├── memory/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── docs/
│   └── architecture.md
├── .gitignore
└── README.md
```

---

## Setup & Installation

### 1. Database Prerequisites

Ensure MySQL is running locally and the database `skillpilot_db` exists:

```sql
CREATE DATABASE IF NOT EXISTS skillpilot_db;
```

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and set your MySQL credentials (`DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME=skillpilot_db`) and optional LLM credentials.

Run the FastAPI server:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify the health endpoint:

```bash
curl http://127.0.0.1:8000/api/health
```

Run backend tests:

```bash
pytest
```

### 3. Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

The frontend runs at `http://127.0.0.1:5173`.
