"""Agent management and execution endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, status

from src.api.deps import PageParams, get_agent_service, get_current_user, pagination
from src.models.user import User
from src.schemas.agent import (
    AgentCreate,
    AgentExecutionPublic,
    AgentPublic,
    AgentRunRequest,
    AgentRunResponse,
    AgentUpdate,
    ToolPublic,
)
from src.schemas.common import PaginationMeta, success_payload
from src.services.agent_service import AgentService

router = APIRouter(prefix="/agents", tags=["Agents"])


@router.get("/tools")
async def list_tools(
    request: Request,
    user: User = Depends(get_current_user),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    tools = await service.list_tools()
    return success_payload(
        data=[
            ToolPublic.model_validate(tool).model_dump(mode="json") for tool in tools
        ],
        request=request,
    )


@router.get("/executions")
async def list_executions(
    request: Request,
    page: PageParams = Depends(pagination),
    user: User = Depends(get_current_user),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    executions = await service.list_executions(
        user.id, offset=page.offset, limit=page.page_size
    )
    total = await service.count_executions(user.id)
    return success_payload(
        data=[
            AgentExecutionPublic.model_validate(execution).model_dump(mode="json")
            for execution in executions
        ],
        request=request,
        pagination=PaginationMeta.build(
            page=page.page, page_size=page.page_size, total=total
        ),
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_agent(
    payload: AgentCreate,
    request: Request,
    user: User = Depends(get_current_user),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    agent = await service.create(user.id, payload)
    return success_payload(
        data=AgentPublic.model_validate(agent).model_dump(mode="json"),
        message="Agent created",
        request=request,
    )


@router.get("")
async def list_agents(
    request: Request,
    page: PageParams = Depends(pagination),
    user: User = Depends(get_current_user),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    agents = await service.list(user.id, offset=page.offset, limit=page.page_size)
    total = await service.count(user.id)
    return success_payload(
        data=[
            AgentPublic.model_validate(agent).model_dump(mode="json")
            for agent in agents
        ],
        request=request,
        pagination=PaginationMeta.build(
            page=page.page, page_size=page.page_size, total=total
        ),
    )


@router.get("/{agent_id}")
async def get_agent(
    agent_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    agent = await service.get(user.id, agent_id)
    return success_payload(
        data=AgentPublic.model_validate(agent).model_dump(mode="json"),
        request=request,
    )


@router.patch("/{agent_id}")
async def update_agent(
    agent_id: uuid.UUID,
    payload: AgentUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    agent = await service.update(user.id, agent_id, payload)
    return success_payload(
        data=AgentPublic.model_validate(agent).model_dump(mode="json"),
        message="Agent updated",
        request=request,
    )


@router.delete("/{agent_id}")
async def delete_agent(
    agent_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    await service.delete(user.id, agent_id)
    return success_payload(message="Agent deleted", request=request)


@router.post("/{agent_id}/run")
async def run_agent(
    agent_id: uuid.UUID,
    payload: AgentRunRequest,
    request: Request,
    user: User = Depends(get_current_user),
    service: AgentService = Depends(get_agent_service),
) -> dict:
    result: AgentRunResponse = await service.run(user.id, agent_id, payload)
    return success_payload(
        data=result.model_dump(mode="json"),
        message="Agent execution completed",
        request=request,
    )
