from fastapi import APIRouter

from app.api.agent import router as agent_router
from app.api.attempts import router as attempts_router
from app.api.feedback import router as feedback_router
from app.api.health import router as health_router
from app.api.mastery import router as mastery_router
from app.api.memories import router as memories_router
from app.api.roadmap import router as roadmap_router
from app.api.sessions import router as sessions_router
from app.api.students import router as students_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(students_router)
api_router.include_router(roadmap_router)
api_router.include_router(mastery_router)
api_router.include_router(sessions_router)
api_router.include_router(attempts_router)
api_router.include_router(memories_router)
api_router.include_router(feedback_router)
api_router.include_router(agent_router)
