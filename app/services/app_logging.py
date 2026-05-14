import logging
from logging.handlers import RotatingFileHandler
import sys
from time import time

from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings


def configure_logging() -> logging.Logger:
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("smart_campus")
    logger.setLevel(logging.INFO)
    if not any(isinstance(handler, RotatingFileHandler) for handler in logger.handlers):
        try:
            handler = RotatingFileHandler(settings.log_dir / "app.log", maxBytes=2_000_000, backupCount=5, encoding="utf-8")
        except PermissionError:
            handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    return logger


class RequestLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        logger = configure_logging()
        started = time()
        response = await call_next(request)
        elapsed_ms = round((time() - started) * 1000, 1)
        logger.info(
            "%s %s %s %.1fms",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response
