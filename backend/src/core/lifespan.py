from fastapi import FastAPI
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from src.core.config import settings
from src.core.logging import get_logger

logger = get_logger(__name__)
logger.setLevel(settings.log_level)
async def lifespan(app:FastAPI) ->AsyncGenerator[None,None]:
    logger.info("Application starting...")
    try:
        # Initialize shared resources here
        # Example:
        # await init_db()
        # await redis_client.ping()
        # await kafka_producer.start()
        logger.info("Application started successfully")
        yield
    except Exception:
        logger.exception("Application startup/runtime error")
        raise
    finally:
        # Close shared resources here
        # Example:
        # await redis_client.aclose()
        # await kafka_producer.stop()
        # await engine.dispose()

        logger.info("Application shutdown completed")