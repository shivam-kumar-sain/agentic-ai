from fastapi import FastAPI,Depends
from src.core.config import settings
from src.core.lifespan import lifespan
from src.core.exception_handlers import ExceptionHandler

class Application:
    def __init__(self):
        self.app = FastAPI(
            title=settings.app_name,
            description=settings.app_description,
            version=settings.app_version,
            debug=settings.debug,
            lifespan=lifespan,
            docs_url=settings.docs_url,
            redoc_url=settings.redoc_url,
            openapi_url=settings.openapi_url
        )

        ExceptionHandler.register_exception_handlers()


    def get_app(self)->FastAPI:
        return self.app

application = Application()
app = application.get_app()