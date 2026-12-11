# SkillPilot AI — System Architecture

## 1. Overview

**SkillPilot AI** is an adaptive personal learning agent built for college students preparing for campus placements (Vlinder AI Agent Hackathon — Track 2: Sidekick). Its core architectural goal is **measurable cross-session adaptation**: demonstrating that later sessions (including Session 5) behave differently from Session 1 using persisted MySQL records, topic mastery, stored memories, and student feedback.

## 2. High-Level Architecture

```text
+-------------------------------------------------------------------+
|                   Frontend (React + TypeScript)                   |
|  Vite + Tailwind CSS + Lucide React + Recharts                    |
|  - Dashboard, AI Assistant, Session 1 vs 5 Comparison, Profile    |
|  - Roadmap, Topic Mastery, Sessions, Question History, Memory     |
|  - Feedback, Settings & Live System/AI Provider Status            |
+---------------------------------+---------------------------------+
                                  | HTTP/JSON (CORS configured)
                                  v
+-------------------------------------------------------------------+
|                    Backend API (FastAPI + Pydantic)               |
|  - /api/health, /api/health/db                                    |
|  - /api/students & /api/students/{id}/(roadmap|mastery|sessions|  |
|    attempts|memories|feedback)                                    |
|  - /api/agent/(chat|plan|learn|assess|adapt|history|execution-    |
|    logs|comparison)                                               |
+---------------------------------+---------------------------------+
                                  |
          +-----------------------+-----------------------+
          v                                               v
+-----------------------------------+   +---------------------------+
|     Multi-Agent Orchestration     |   |   LLMProvider Abstraction |
|  - MainOrchestrator               |   |  - Deterministic Fallback |
|  - PlanningAgent                  |   |    (Active when no key)   |
|  - LearningAgent                  |   |  - OpenAI-compatible API  |
|  - AssessmentAgent                |   |  - Amazon Nova Lite       |
|  - AdaptationAgent                |   |    (Bedrock, optional)    |
|  - AgentToolbox (15 MySQL tools)  |   +---------------------------+
|  - Memory Manager (ranked/dedup)  |
+-----------------+-----------------+
                  |
                  v
+-----------------------------------+
|     MySQL 8.0 (skillpilot_db)     |
|  1. students                      |
|  2. roadmap_items                 |
|  3. topic_masteries               |
|  4. learning_sessions             |
|  5. question_attempts             |
|  6. agent_memories                |
|  7. user_feedback                 |
|  8. generated_questions           |
|  9. agent_execution_logs          |
+-----------------------------------+
```

## 3. Component Responsibilities

### Backend (`backend/app/`)
- **`core/config.py`**: Loads `backend/.env` for MySQL (`mysql+pymysql`) and LLM configuration (`LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, AWS Bedrock keys).
- **`database/`**: Enforces `mysql+pymysql` connectivity (no SQLite fallback), session lifecycle (`get_db`, `session_scope`), and schema creation (`create_tables`).
- **`services/llm_provider.py`**: `LLMProvider` validates structured Pydantic outputs from external LLM providers and falls back transparently to deterministic educational logic when `LLM_PROVIDER=fallback`, credentials are missing, or an external call fails. Never fabricates external LLM execution.
- **`agents/`**:
  - `MainOrchestrator`: Classifies chat intent, gathers `StudentContext`, invokes the specialized agent, and persists `AgentExecutionLog`.
  - `PlanningAgent`: Generates multi-subject placement roadmaps (Quantitative Aptitude, Logical Reasoning, Verbal Ability, Programming Fundamentals) and daily tasks.
  - `LearningAgent`: Generates validated, non-repetitive questions (`generated_questions`, hiding `correct_answer` prior to assessment) and adapts explanation complexity from memories/preferences.
  - `AssessmentAgent`: Evaluates student answers, writes `question_attempts`, updates `topic_masteries`, and saves `weakness`/`strength` memories.
  - `AdaptationAgent`: Evaluates attempts, memories, and feedback to update teaching strategy/difficulty with an explicit explanation of why each decision was made.
  - `AgentToolbox`: 15 reusable tools delegating strictly through Phase 3 CRUD services.
- **`memory/manager.py`**: Relevance-ranked retrieval and deduplicated storage in `agent_memories`.
- **`evaluation/`**: Curated question templates, `validate_generated_question`, and `evaluate_student_answer`.

## 4. Security & Authentication Status

- **Current Isolation**: Student-scoped API routes (`/api/students/{student_id}/...`), cross-student `session_id` ownership verification, server-side hiding of `correct_answer` prior to answer submission, and optional `X-Authenticated-Student-Id` header mismatch rejection (`403 Forbidden`) in `backend/app/api/dependencies.py`.
- **Production Prerequisite**: Full user authentication (password hashing, login endpoints, and signed JWT/session verification) is **not yet implemented**. Do not expose SkillPilot AI publicly as a secure multi-user production application without implementing server-side authentication and deriving `student_id` from verified credentials.
