"""Composition root for application-wide singletons."""

from __future__ import annotations

from fastapi.concurrency import run_in_threadpool

from src.agents.orchestrator import AgentOrchestrator
from src.chunking.text_chunker import TextChunker
from src.core.cache import CacheService
from src.core.config import Settings
from src.core.logging import get_logger
from src.core.security import SecurityManager
from src.database.session import Database
from src.embeddings.factory import create_embedding_provider
from src.ingestion.extractors import DocumentExtractor
from src.llm.factory import create_llm_provider
from src.prompts.system import DEFAULT_AGENT_SYSTEM_PROMPT
from src.repositories.agent_repository import AgentRepository, ToolRepository
from src.repositories.user_repository import UserRepository
from src.retrieval.retriever import Retriever
from src.schemas.memory import ComponentHealth
from src.services.document_service import DocumentProcessor
from src.tools.registry import build_tool_registry
from src.utils.storage import FileStorage
from src.vectordb.factory import create_vector_store

logger = get_logger(__name__)

DEFAULT_AGENT_TOOLS = [
    "calculator",
    "current_time",
    "knowledge_search",
    "remember_fact",
]


class Container:
    """Builds and owns long-lived application resources."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.database = Database(settings)
        self.cache = CacheService(settings)
        self.embeddings = create_embedding_provider(settings)
        self.vector_store = create_vector_store(settings)
        self.llm = create_llm_provider(settings)
        self.retriever = Retriever(
            self.embeddings, self.vector_store, settings, self.cache
        )
        self.tool_registry = build_tool_registry(self.retriever)
        self.orchestrator = AgentOrchestrator(
            self.llm, self.tool_registry, settings
        )
        self.storage = FileStorage(settings)
        self.extractor = DocumentExtractor()
        self.chunker = TextChunker.from_settings(settings)
        self.processor = DocumentProcessor(
            self.database.session_factory,
            settings,
            self.embeddings,
            self.vector_store,
            self.extractor,
            self.chunker,
        )

    async def startup(self) -> None:
        self.settings.data_path.mkdir(parents=True, exist_ok=True)
        self.settings.upload_path.mkdir(parents=True, exist_ok=True)
        await self.database.initialize()
        await self.cache.startup()
        await self._seed()
        logger.info(
            "Application resources initialised (llm=%s, embeddings=%s, vector=%s, cache=%s)",
            self.llm.provider_name,
            self.embeddings.provider_name,
            self.vector_store.provider_name,
            self.cache.backend,
        )

    async def shutdown(self) -> None:
        await self.cache.close()
        await self.llm.close()
        await self.vector_store.close()
        await self.database.dispose()

    async def _seed(self) -> None:
        async with self.database.session_factory() as session:
            tools = ToolRepository(session)
            for tool in self.tool_registry.list_tools():
                await tools.upsert(
                    name=tool.name,
                    description=tool.description,
                    parameters=tool.parameters,
                    is_builtin=True,
                )

            agents = AgentRepository(session)
            default_agent = await agents.get_default(self.settings.default_agent_name)
            if default_agent is None:
                await agents.create(
                    owner_id=None,
                    name=self.settings.default_agent_name,
                    description=(
                        "Default private assistant with calculator, time, knowledge "
                        "base search and long-term memory tools."
                    ),
                    system_prompt=DEFAULT_AGENT_SYSTEM_PROMPT,
                    tools=DEFAULT_AGENT_TOOLS,
                    is_public=True,
                )
                logger.info("Seeded default agent '%s'", self.settings.default_agent_name)

            if self.settings.admin_email and self.settings.admin_password:
                users = UserRepository(session)
                admin = await users.get_by_email(self.settings.admin_email)
                if admin is None:
                    if len(self.settings.admin_password) < self.settings.password_min_length:
                        logger.warning("Admin seed skipped: password is too short")
                    else:
                        security = SecurityManager(self.settings)
                        hashed = await run_in_threadpool(
                            security.hash_password, self.settings.admin_password
                        )
                        await users.create(
                            email=self.settings.admin_email,
                            hashed_password=hashed,
                            full_name="Administrator",
                            role="admin",
                        )
                        logger.info(
                            "Seeded administrator account %s", self.settings.admin_email
                        )
            await session.commit()

    async def readiness(self) -> tuple[bool, str, list[ComponentHealth]]:
        components: list[ComponentHealth] = []
        database_ok = await self.database.ping()
        components.append(
            ComponentHealth(
                name="database",
                status="healthy" if database_ok else "unhealthy",
                detail=None if database_ok else "connection failed",
            )
        )

        redis_ok = await self.cache.ping()
        if not self.settings.redis_enabled:
            components.append(
                ComponentHealth(
                    name="redis", status="disabled", detail="using in-memory cache"
                )
            )
        elif redis_ok:
            components.append(ComponentHealth(name="redis", status="healthy"))
        else:
            components.append(
                ComponentHealth(
                    name="redis",
                    status="degraded",
                    detail=f"unreachable; cache backend is {self.cache.backend}",
                )
            )

        vector_ok, vector_detail = await self.vector_store.health()
        components.append(
            ComponentHealth(
                name="vector_store",
                status="healthy" if vector_ok else "degraded",
                detail=vector_detail,
            )
        )

        llm_ok, llm_detail = await self.llm.health()
        components.append(
            ComponentHealth(
                name="llm",
                status="healthy" if llm_ok else "unhealthy",
                detail=llm_detail,
            )
        )

        embeddings_ok, embeddings_detail = await self.embeddings.health()
        components.append(
            ComponentHealth(
                name="embeddings",
                status="healthy" if embeddings_ok else "degraded",
                detail=embeddings_detail,
            )
        )

        if not database_ok:
            status = "unhealthy"
        elif not (redis_ok or not self.settings.redis_enabled) or not vector_ok or not llm_ok:
            status = "degraded"
        else:
            status = "healthy"
        return database_ok and llm_ok, status, components
