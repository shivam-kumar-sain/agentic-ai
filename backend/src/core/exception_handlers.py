from fastapi.exceptions import RequestValidationError
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from src.core.logging import get_logger
from src.core.config import settings

class ExceptionHandler:
    def __init__(self):
         self.logger = get_logger(self.__class__.__name__)
         self.logger.setLevel(settings.log_level)
         self.register_exception_handlers()

    def register_exception_handlers(self):

            @self.app.exception_handler(
                RequestValidationError
            )
            async def validation_exception_handler(
                request: Request,
                exc: RequestValidationError
            ):
                self.logger.warning("Validation error: %s %s",request.method,request.url.path)

                return JSONResponse(
                    status_code=422,
                    content={
                        "success": False,
                        "message": "Validation error",
                        "errors": exc.errors(),
                    }
                )

            @self.app.exception_handler(StarletteHTTPException)
            async def http_exception_handler(request: Request,exc: StarletteHTTPException):
                return JSONResponse(
                    status_code=exc.status_code,
                    content={
                        "success": False,
                        "message": str(exc.detail),
                    },
                    headers=exc.headers,
                )

            @self.app.exception_handler(Exception)
            async def global_exception_handler(
                request: Request,
                exc: Exception
            ):
                self.logger.exception(
                    "Unhandled exception: %s %s",
                    request.method,
                    request.url.path
                )

                return JSONResponse(
                    status_code=500,
                    content={
                        "success": False,
                        "message": "Internal server error",
                    }
                )
