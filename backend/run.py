"""Development/production server entry point.

Usage:
    python run.py
or:
    uvicorn main:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import uvicorn
from src.core.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "main:app",
        host=settings.server_host,
        port=settings.server_port,
        reload=settings.server_reload and not settings.is_production,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
