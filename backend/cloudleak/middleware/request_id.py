"""Request ID propagation and structured request logging middleware."""

from __future__ import annotations

import logging
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from cloudleak.middleware.redact import redact_text

logger = logging.getLogger("cloudleak.http")


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Ensure every HTTP request/response carries X-Request-Id."""

    async def dispatch(self, request: Request, call_next) -> Response:
        req_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
        request.state.request_id = req_id
        auth_header = request.headers.get("Authorization")
        if auth_header:
            logger.debug("Incoming request %s %s auth=%s", request.method, request.url.path, redact_text(auth_header))
        response = await call_next(request)
        response.headers["X-Request-Id"] = req_id
        return response
