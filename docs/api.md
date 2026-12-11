# SkillPilot AI — REST API Reference

Base URL: `http://127.0.0.1:8000/api`  
Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

All student-owned resources enforce **student-specific data isolation**: records are scoped under `/api/students/{student_id}/...`, queries filter by `student_id`, and any optional `session_id` must belong to the same `student_id` (returning `404` otherwise).

---

## 1. Health & Diagnostics

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Application status (`healthy` / `degraded`), version, LLM provider, and MySQL connectivity status. |
| `GET` | `/api/health/db` | Detailed MySQL diagnostics (`mysql+pymysql` driver, database name, and existing table list). |

---

## 2. Students (`/api/students`)

| Method | Endpoint | Status | Description |
| --- | --- | --- | --- |
| `POST` | `/api/students` | `201`, `409`, `422` | Create a student profile (unique normalized email). |
| `GET` | `/api/students` | `200` | List student profiles (`skip`, `limit`). |
| `GET` | `/api/students/{student_id}` | `200`, `404` | Retrieve a student profile by ID. |
| `PATCH` | `/api/students/{student_id}` | `200`, `404`, `409`, `422` | Partially update student goals, level, or preferred style. |
| `DELETE` | `/api/students/{student_id}` | `204`, `404` | Delete a student profile and cascade all isolated records. |

---

## 3. Roadmap Items (`/api/students/{student_id}/roadmap`)

| Method | Endpoint | Status | Description |
| --- | --- | --- | --- |
| `POST` | `/api/students/{student_id}/roadmap` | `201`, `404`, `422` | Create a roadmap milestone (`category`: `aptitude \| dsa \| core_cs \| coding`, `priority`: `1..10`). |
| `GET` | `/api/students/{student_id}/roadmap` | `200`, `404` | List roadmap milestones (optional `?status=` and `?category=` filters). |
| `GET` | `/api/students/{student_id}/roadmap/{item_id}` | `200`, `404` | Retrieve a single student-owned roadmap item. |
| `PATCH` | `/api/students/{student_id}/roadmap/{item_id}` | `200`, `404`, `422` | Update status, priority, mastery score, or notes. |
| `DELETE` | `/api/students/{student_id}/roadmap/{item_id}` | `204`, `404` | Delete a student-owned roadmap item. |

---

## 4. Topic Mastery (`/api/students/{student_id}/mastery`)

| Method | Endpoint | Status | Description |
| --- | --- | --- | --- |
| `POST` | `/api/students/{student_id}/mastery` | `201`, `404`, `409`, `422` | Create a topic mastery record (`correct_count <= attempts_count`, unique `(student_id, topic)`). |
| `GET` | `/api/students/{student_id}/mastery` | `200`, `404` | List topic masteries (optional `?classification=` and `?category=`). |
| `GET` | `/api/students/{student_id}/mastery/{mastery_id}` | `200`, `404` | Retrieve a student-owned topic mastery record. |
| `PATCH` | `/api/students/{student_id}/mastery/{mastery_id}` | `200`, `404`, `409`, `422` | Update attempts, accuracy, mastery score, or classification (`weak \| developing \| strong`). |
| `DELETE` | `/api/students/{student_id}/mastery/{mastery_id}` | `204`, `404` | Delete a student-owned topic mastery record. |

---

## 5. Learning Sessions (`/api/students/{student_id}/sessions`)

| Method | Endpoint | Status | Description |
| --- | --- | --- | --- |
| `POST` | `/api/students/{student_id}/sessions` | `201`, `404`, `422` | Create a session (auto-increments `session_number` per student if omitted). |
| `GET` | `/api/students/{student_id}/sessions` | `200`, `404` | List student sessions ordered by `session_number`. |
| `GET` | `/api/students/{student_id}/sessions/{session_id}` | `200`, `404` | Retrieve a student-owned learning session. |
| `PATCH` | `/api/students/{student_id}/sessions/{session_id}` | `200`, `404`, `422` | Update focus topic, difficulty, teaching strategy, summary, or `ended_at`. |
| `DELETE` | `/api/students/{student_id}/sessions/{session_id}` | `204`, `404` | Delete a student-owned learning session. |

---

## 6. Question Attempts (`/api/students/{student_id}/attempts`)

| Method | Endpoint | Status | Description |
| --- | --- | --- | --- |
| `POST` | `/api/students/{student_id}/attempts` | `201`, `404`, `422` | Record an attempt (`category`: `aptitude \| programming`, `score`: `0..100`). Validates `session_id` ownership. |
| `GET` | `/api/students/{student_id}/attempts` | `200`, `404` | List attempts (optional `?session_id=`, `?topic=`, `?category=`). |
| `GET` | `/api/students/{student_id}/attempts/{attempt_id}` | `200`, `404` | Retrieve a student-owned question attempt. |
| `PATCH` | `/api/students/{student_id}/attempts/{attempt_id}` | `200`, `404`, `422` | Update student answer, correctness, score, or evaluation feedback. |
| `DELETE` | `/api/students/{student_id}/attempts/{attempt_id}` | `204`, `404` | Delete a student-owned question attempt. |

---

## 7. Agent Memories (`/api/students/{student_id}/memories`)

| Method | Endpoint | Status | Description |
| --- | --- | --- | --- |
| `POST` | `/api/students/{student_id}/memories` | `201`, `404`, `422` | Persist a memory (`memory_type`: `weakness \| strength \| preference \| milestone \| adaptation_rule`, `confidence`: `0..1`). |
| `GET` | `/api/students/{student_id}/memories` | `200`, `404` | List memories (optional `?memory_type=`, `?topic=`, `?session_id=`). |
| `GET` | `/api/students/{student_id}/memories/{memory_id}` | `200`, `404` | Retrieve a student-owned memory record. |
| `PATCH` | `/api/students/{student_id}/memories/{memory_id}` | `200`, `404`, `422` | Update memory classification, content, or confidence. |
| `DELETE` | `/api/students/{student_id}/memories/{memory_id}` | `204`, `404` | Delete a student-owned memory record. |

---

## 8. User Feedback (`/api/students/{student_id}/feedback`)

| Method | Endpoint | Status | Description |
| --- | --- | --- | --- |
| `POST` | `/api/students/{student_id}/feedback` | `201`, `404`, `422` | Submit feedback (`rating`: `1..5`, optional `pace_feedback`, `style_preference`, `comment`, `applied_adaptation`). |
| `GET` | `/api/students/{student_id}/feedback` | `200`, `404` | List feedback entries (optional `?session_id=`). |
| `GET` | `/api/students/{student_id}/feedback/{feedback_id}` | `200`, `404` | Retrieve a student-owned feedback entry. |
| `PATCH` | `/api/students/{student_id}/feedback/{feedback_id}` | `200`, `404`, `422` | Update feedback or recorded `applied_adaptation`. |
| `DELETE` | `/api/students/{student_id}/feedback/{feedback_id}` | `204`, `404` | Delete a student-owned feedback entry. |

---

## 9. Multi-Agent AI Orchestration (`/api/agent`)

All `/api/agent/*` routes accept an optional `X-Authenticated-Student-Id` header and reject mismatched student access with `403 Forbidden`.

| Method | Endpoint | Status | Description |
| --- | --- | --- | --- |
| `POST` | `/api/agent/chat` | `200`, `403`, `404`, `422` | Natural-language entry routed by `MainOrchestrator` to Planning, Learning, Assessment, or Adaptation agent. |
| `POST` | `/api/agent/plan` | `200`, `403`, `404`, `422` | Generate personalized placement roadmap & daily tasks via `PlanningAgent` and persist to `roadmap_items`. |
| `POST` | `/api/agent/learn` | `200`, `403`, `404`, `422` | Generate adaptive explanations and validated, non-repetitive practice questions via `LearningAgent` (omits `correct_answer`). |
| `POST` | `/api/agent/assess` | `200`, `403`, `404`, `422` | Evaluate submitted answers via `AssessmentAgent`, persist `question_attempts`, update `topic_masteries`, and detect weak/strong topics. |
| `POST` | `/api/agent/adapt` | `200`, `403`, `404`, `422` | Analyze performance, memories, and feedback via `AdaptationAgent`, explaining and persisting adapted difficulty/style rules. |
| `GET` | `/api/agent/history/{student_id}` | `200`, `403`, `404` | Consolidated sessions, attempts, memories, feedback, and recent agent executions for `student_id`. |
| `GET` | `/api/agent/execution-logs/{student_id}` | `200`, `403`, `404` | Technical execution traces (selected agent, tools executed, decision, rationale, LLM/fallback status). |
| `GET` | `/api/agent/comparison/{student_id}` | `200`, `403`, `404` | Real MySQL-backed comparison between Session 1 and Session 5 (or latest session), including mastery, attempts, feedback, memories, and observed deltas. |

---

## Error Responses

- `404 Not Found`: Missing student, missing resource, or attempting to access/link another student's resource.
- `409 Conflict`: Uniqueness constraint violation (duplicate student email or duplicate `(student_id, topic)` mastery).
- `422 Unprocessable Content`: Request schema or domain validation failure (e.g., invalid email, out-of-range rating/score, `correct_count > attempts_count`).
- `503 Service Unavailable`: MySQL connectivity or SQLAlchemy operational error.
