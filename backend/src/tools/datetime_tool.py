"""Current time tool."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.core.exceptions import AppValidationError
from src.tools.base import BaseTool, ToolContext


class CurrentTimeTool(BaseTool):
    name = "current_time"
    description = (
        "Return the current date and time in UTC or in an IANA timezone such as "
        "'Asia/Kolkata'."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "timezone": {
                "type": "string",
                "description": "IANA timezone name (default: UTC)",
            }
        },
        "additionalProperties": False,
    }

    async def execute(self, arguments: dict[str, Any], context: ToolContext) -> str:
        timezone_name = str(arguments.get("timezone") or "UTC")
        try:
            tz = UTC if timezone_name.upper() == "UTC" else ZoneInfo(timezone_name)
        except ZoneInfoNotFoundError as exc:
            raise AppValidationError(f"Unknown timezone: {timezone_name}") from exc
        now = datetime.now(tz)
        return now.strftime("%Y-%m-%d %H:%M:%S %Z (UTC%z)")
