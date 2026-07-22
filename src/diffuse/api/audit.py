"""Structured audit logging middleware.

Logs every API request/response as structured JSON — never log raw request bodies.
Only SHA-256 hashes of request bodies are recorded.
"""

import hashlib
import json
import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("diffuse.audit")


class AuditMiddleware(BaseHTTPMiddleware):
    """Starlette middleware that logs structured audit records.

    For every request/response pair, logs a JSON record with:
      {timestamp, method, path, user_id, request_body_sha256, response_status, latency_ms}
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        start_time = time.perf_counter()

        # Extract user_id from JWT payload if present
        user_id = None
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            # Don't decode here — auth.py handles that.
            # Just log the presence of a token for now.
            user_id = "authenticated"  # auth.py sets on request.state in real flow

        # Hash the request body (if any)
        body_sha256 = ""
        try:
            body_bytes = await request.body()
            if body_bytes:
                body_sha256 = hashlib.sha256(body_bytes).hexdigest()
        except Exception:
            body_sha256 = "<error>"

        # Process request
        response: Response = await call_next(request)

        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)

        audit_record = json.dumps({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "method": request.method,
            "path": request.url.path,
            "user_id": user_id,
            "request_body_sha256": body_sha256,
            "response_status": response.status_code,
            "latency_ms": latency_ms,
        })

        logger.info(audit_record)

        return response
