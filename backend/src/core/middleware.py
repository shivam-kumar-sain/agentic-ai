from fastapi.middleware.cors import CORSMiddleware
from src.core.config import settings
class Middleware:
    def register_middleware(self):

        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.CORS_ORIGINS,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )