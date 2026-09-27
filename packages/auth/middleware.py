import logging
import time
from typing import Dict, List, Tuple
from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("assetops.security_middleware")


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    In-memory rate limiter per IP / Client for high-risk endpoints (e.g. /api/v1/investigate).
    """

    def __init__(self, app, max_requests: int = 30, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.client_requests: Dict[str, List[float]] = {}

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path.startswith("/api/v1/investigate"):
            client_ip = request.client.host if request.client else "127.0.0.1"
            now = time.time()
            
            # Clean up window
            timestamps = self.client_requests.get(client_ip, [])
            timestamps = [ts for ts in timestamps if now - ts < self.window_seconds]
            
            if len(timestamps) >= self.max_requests:
                logger.warning(f"Rate limit exceeded for IP {client_ip} on {request.url.path}")
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Rate limit exceeded. Please try again later."},
                )
            
            timestamps.append(now)
            self.client_requests[client_ip] = timestamps

        return await call_next(request)


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """
    Enforces payload body size limits (e.g. max 100 KB) to prevent DoS attacks.
    """

    def __init__(self, app, max_bytes: int = 100 * 1024):
        super().__init__(app)
        self.max_bytes = max_bytes

    async def dispatch(self, request: Request, call_next) -> Response:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > self.max_bytes:
                    logger.warning(f"Request body size {content_length} exceeds limit {self.max_bytes}")
                    return JSONResponse(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        content={"detail": f"Request body exceeds size limit of {self.max_bytes} bytes."},
                    )
            except ValueError:
                pass

        return await call_next(request)
