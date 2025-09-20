import logging
import time
from typing import Callable

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from app.shared.correlation_id import correlation_id_var, generate_correlation_id

log = logging.getLogger("app.http")


def _client_ip(req: Request) -> str:
    # 게이트웨이 뒤라면 X-Forwarded-For 우선
    xff = req.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return req.client.host if req.client else "-"


class AccessLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable):
        start = time.perf_counter()
        path = request.url.path
        method = request.method
        ip = _client_ip(request)
        ua = request.headers.get("user-agent", "-")

        correlation_id = (
            request.headers.get("X-Request-ID") or generate_correlation_id()
        )
        # ContextVar에 ID 설정
        id_token = correlation_id_var.set(correlation_id)

        try:
            response = await call_next(request)

            response.headers["X-Request-ID"] = correlation_id

            status = response.status_code
            dur_ms = int((time.perf_counter() - start) * 1000)
            log.info(
                "http %s %s -> %s (%d ms) ip=%s ua=%s",
                method,
                path,
                status,
                dur_ms,
                ip,
                ua,
            )
            correlation_id_var.reset(id_token)
            return response
        except Exception:
            dur_ms = int((time.perf_counter() - start) * 1000)
            log.exception(
                "http %s %s -> 500 (%d ms) ip=%s ua=%s", method, path, dur_ms, ip, ua
            )
            raise
