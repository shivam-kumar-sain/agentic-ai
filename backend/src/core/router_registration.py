from src.core.config import settings
from src.core.logging import get_logger
from src.api.v1.chat_router import chat_router
class RouterRegistration:
    def __init__(self):
        self.logger = get_logger(self.__class__.__name__)
        self.logger.setLevel(settings.log_level)

    def register_routes(self):
        self.app.include_router(chat_router,prefix="/api/v1")

        @self.app.get("/health",tags=["Health"],summary="Application health check")
        async def health_check():
            return {
                "success": True,
                "message": "Application is running",
                "status": "healthy",
            }