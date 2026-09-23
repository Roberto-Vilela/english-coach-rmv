"""Backend logging: console plus rotating-style file output for the Logs page."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

_configured = False


def setup_logging() -> None:
    global _configured
    if _configured:
        return
    _configured = True

    from app.core.config import settings

    formatter = logging.Formatter("%(asctime)s | %(levelname)-8s | %(name)s: %(message)s")
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    if not any(isinstance(existing, logging.StreamHandler) for existing in root.handlers):
        root.addHandler(handler)

    try:
        log_dir = Path(settings.log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_dir / settings.log_file, maxBytes=2 * 1024 * 1024, backupCount=3
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(logging.INFO)
        root.addHandler(file_handler)
        for noisy in ("httpx", "httpcore", "uvicorn.access"):
            logging.getLogger(noisy).setLevel(logging.WARNING)
    except Exception:
        logging.getLogger(__name__).exception("Could not configure file logging")
