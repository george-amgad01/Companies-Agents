"""Application logging configuration."""

from __future__ import annotations

import logging
import sys

from app.config.settings import get_settings


def configure_logging() -> None:
    settings = get_settings()
    level = logging.DEBUG if settings.flask_debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        stream=sys.stdout,
    )
    # Never log secrets or credentials.
    logging.getLogger("app.integrations.kilo_gateway").setLevel(
        logging.WARNING if settings.flask_env == "production" else logging.INFO
    )


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
