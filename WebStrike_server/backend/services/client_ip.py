"""从 Starlette/FastAPI Request 解析对端 IP（X-Forwarded-For / X-Real-IP / client）。"""
from __future__ import annotations

from starlette.requests import Request


def get_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        ip = forwarded_for.split(",")[0].strip()
        if ip:
            return ip
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()
    if request.client:
        return request.client.host or "unknown"
    return "unknown"
