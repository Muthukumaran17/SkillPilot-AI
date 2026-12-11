from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from app.agents.orchestrator import (
    MainOrchestrator,
    get_agent_history,
    get_session_comparison,
    list_execution_logs,
)
from app.api.dependencies import verify_student_authorization
from app.database.session import get_db
from app.schemas.agent import (
    AgentAdaptRequest,
    AgentAssessRequest,
    AgentChatRequest,
    AgentExecutionLogRead,
    AgentHistoryResponse,
    AgentLearnRequest,
    AgentOrchestrationResponse,
    AgentPlanRequest,
    SessionComparisonResponse,
)

router = APIRouter(prefix="/agent", tags=["Multi-Agent AI"])


def get_orchestrator() -> MainOrchestrator:
    return MainOrchestrator()


@router.post("/chat", response_model=AgentOrchestrationResponse)
def agent_chat(
    payload: AgentChatRequest,
    db: Session = Depends(get_db),
    x_authenticated_student_id: int | None = Header(default=None),
) -> AgentOrchestrationResponse:
    """Route a conversational request through MainOrchestrator to the best specialized agent."""
    verify_student_authorization(payload.student_id, x_authenticated_student_id)
    return get_orchestrator().run_chat(db, payload)


@router.post("/plan", response_model=AgentOrchestrationResponse)
def agent_plan(
    payload: AgentPlanRequest,
    db: Session = Depends(get_db),
    x_authenticated_student_id: int | None = Header(default=None),
) -> AgentOrchestrationResponse:
    """Generate and persist a personalized placement roadmap via PlanningAgent."""
    verify_student_authorization(payload.student_id, x_authenticated_student_id)
    return get_orchestrator().run_plan(db, payload)


@router.post("/learn", response_model=AgentOrchestrationResponse)
def agent_learn(
    payload: AgentLearnRequest,
    db: Session = Depends(get_db),
    x_authenticated_student_id: int | None = Header(default=None),
) -> AgentOrchestrationResponse:
    """Generate adaptive explanations and validated practice questions via LearningAgent."""
    verify_student_authorization(payload.student_id, x_authenticated_student_id)
    return get_orchestrator().run_learn(db, payload)


@router.post("/assess", response_model=AgentOrchestrationResponse)
def agent_assess(
    payload: AgentAssessRequest,
    db: Session = Depends(get_db),
    x_authenticated_student_id: int | None = Header(default=None),
) -> AgentOrchestrationResponse:
    """Evaluate a student's answer, record MySQL attempt/mastery, and identify weak topics."""
    verify_student_authorization(payload.student_id, x_authenticated_student_id)
    return get_orchestrator().run_assess(db, payload)


@router.post("/adapt", response_model=AgentOrchestrationResponse)
def agent_adapt(
    payload: AgentAdaptRequest,
    db: Session = Depends(get_db),
    x_authenticated_student_id: int | None = Header(default=None),
) -> AgentOrchestrationResponse:
    """Analyze performance, feedback, and memories to adapt difficulty and teaching style."""
    verify_student_authorization(payload.student_id, x_authenticated_student_id)
    return get_orchestrator().run_adapt(db, payload)


@router.get("/history/{student_id}", response_model=AgentHistoryResponse)
def agent_history(
    student_id: int,
    db: Session = Depends(get_db),
    x_authenticated_student_id: int | None = Header(default=None),
) -> AgentHistoryResponse:
    """Retrieve consolidated learning sessions, attempts, memories, feedback, and agent logs."""
    verify_student_authorization(student_id, x_authenticated_student_id)
    return get_agent_history(db, student_id)


@router.get("/execution-logs/{student_id}", response_model=list[AgentExecutionLogRead])
def agent_execution_logs(
    student_id: int,
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    x_authenticated_student_id: int | None = Header(default=None),
) -> list[AgentExecutionLogRead]:
    """Retrieve technical multi-agent execution logs isolated to student_id."""
    verify_student_authorization(student_id, x_authenticated_student_id)
    return list_execution_logs(db, student_id, limit=limit)


@router.get("/comparison/{student_id}", response_model=SessionComparisonResponse)
def agent_session_comparison(
    student_id: int,
    db: Session = Depends(get_db),
    x_authenticated_student_id: int | None = Header(default=None),
) -> SessionComparisonResponse:
    """Compare Session 1 vs Session 5 (or latest session) from real MySQL persistence."""
    verify_student_authorization(student_id, x_authenticated_student_id)
    return get_session_comparison(db, student_id)
