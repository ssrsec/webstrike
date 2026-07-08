"""
审计日志列表与清空（清空后仅保留一条「清空」记录）。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from deps.auth import require_console_user
from services.audit_log import clear_all_audit_logs, client_ip_from_request, list_audit_logs

router = APIRouter()


class AuditLogListResponse(BaseModel):
    items: list[dict[str, Any]]
    total: int
    page: int
    page_size: int


@router.get("/audit-logs", response_model=AuditLogListResponse)
async def get_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str = Query("", max_length=200),
    _: str = Depends(require_console_user),
):
    items, total = await list_audit_logs(q=q, page=page, page_size=page_size)
    return AuditLogListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


class ClearAuditResponse(BaseModel):
    ok: bool = True
    deleted_count: int


@router.post("/audit-logs/clear", response_model=ClearAuditResponse)
async def post_clear_audit_logs(
    request: Request,
    username: str = Depends(require_console_user),
):
    deleted = await clear_all_audit_logs(
        operator_username=username,
        client_ip=client_ip_from_request(request),
        user_agent=request.headers.get("user-agent") or "",
    )
    return ClearAuditResponse(deleted_count=deleted)
