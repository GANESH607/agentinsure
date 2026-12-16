"""Logging setup shared by the API services."""

import logging

from agentinsure_core.config.settings import settings


def configure_logging() -> None:
    """Configure concise process-wide logging."""
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
