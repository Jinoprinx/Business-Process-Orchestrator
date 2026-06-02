"""Main entry point to run the business process orchestrator API server."""

from __future__ import annotations

import uvicorn

from orchestrator.config import get_settings


def main() -> None:
    """Run the API server with Uvicorn."""
    settings = get_settings()
    # If in debug mode, reload is enabled
    uvicorn.run(
        "orchestrator.api:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
    )


if __name__ == "__main__":
    main()
