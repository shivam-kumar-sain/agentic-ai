"""API v1 router aggregation."""

from fastapi import APIRouter

from src.api.v1.admin_router import router as admin_router
from src.api.v1.agent_router import router as agent_router
from src.api.v1.auth_router import router as auth_router
from src.api.v1.chat_router import router as chat_router
from src.api.v1.document_router import documents_router, knowledge_bases_router
from src.api.v1.memory_router import router as memory_router
from src.api.v1.usage_router import router as usage_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(chat_router)
api_router.include_router(knowledge_bases_router)
api_router.include_router(documents_router)
api_router.include_router(agent_router)
api_router.include_router(memory_router)
api_router.include_router(usage_router)
api_router.include_router(admin_router)

__all__ = ["api_router"]
