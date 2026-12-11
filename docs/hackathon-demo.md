# SkillPilot AI — Hackathon Demonstration Guide

This guide describes how to run a live, end-to-end demonstration of **SkillPilot AI** using real MySQL persistence (`skillpilot_db`) and the multi-agent backend.

---

## Current Runtime Configuration

- **Database:** MySQL 8.0 (`skillpilot_db`) via `mysql+pymysql`
- **Backend:** FastAPI on `http://127.0.0.1:8000`
- **Frontend:** React + Vite on `http://127.0.0.1:5173`
- **AI Provider Mode:** Currently running in **Deterministic Fallback** mode (`LLM_PROVIDER=fallback` in `backend/.env` when no external LLM API key or AWS Bedrock credentials are configured). External LLM execution is never fabricated; the UI Activity Panel and System Link explicitly display whether Deterministic Fallback or an external LLM answered each request.

---

## Pre-Demo Verification

1. Ensure MySQL is running and `backend/.env` contains valid `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, and `DB_NAME=skillpilot_db`.
2. Start the backend:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
3. Start the frontend:
   ```powershell
   cd frontend
   npm run dev -- --port 5173
   ```
4. Open `http://127.0.0.1:5173` and confirm the sidebar **System Link** shows `API & MySQL connected` and `AI: Deterministic Fallback` (or your configured external provider).

---

## Live Demo Script (Session 1 → Session 5 Adaptation)

1. **Register Student (`My Profile`)**:
   - Register a new student (e.g., Goal: *Prepare for campus placements in 30 days*, Level: *Intermediate*, Style: *Balanced*).
2. **Generate Personalized Roadmap (`AI Assistant` → `Run Planning Agent`)**:
   - Click **Run Planning Agent** or ask *"Create a 30-day campus placement preparation plan"*.
   - Show the **Agent Activity Panel** (`PlanningAgent`, tools executed, and rationale) and verify the generated milestones appear under **Learning Roadmap**.
3. **Session 1 Practice (`AI Assistant` → `Generate Question`)**:
   - Select **Quantitative Aptitude** / **Time and Work** and click **Generate Question**.
   - Point out that `correct_answer` is withheld from the client until submission.
4. **Assess Incorrect Answer (`Submit for Assessment`)**:
   - Submit an incorrect option to trigger `AssessmentAgent`.
   - Show the mistake breakdown, step-by-step solution, updated **Topic Mastery** (`weak`), and newly stored `weakness` memory in **Agent Memory**.
5. **Submit Feedback & Trigger Adaptation (`Quick Session Feedback`)**:
   - Enter *"Please give step-by-step explanations"* and click **Submit & Adapt**.
   - Show `AdaptationAgent`'s explicit explanation of why difficulty and teaching style changed.
6. **Progress to Session 5 & Compare (`Learning Sessions` → `AI Assistant` → `Session 1 vs 5`)**:
   - Close Session 1 and start subsequent sessions up to **Session #5**, then generate a new **Time and Work** question.
   - Observe that Session 5 automatically uses `step_by_step` explanations, adjusted difficulty, and a non-repetitive question.
   - Open **Session 1 vs 5** in the sidebar to show the real MySQL side-by-side comparison of Session 1 vs Session 5, assessment results, feedback, and retrieved memories.
7. **Reload Proof**:
   - Refresh the browser (`F5`) and verify all persisted student data, sessions, mastery, memories, and comparison metrics remain intact from MySQL.
