"""
首次部署或空库时写入一条「系统部署」审计日志，作为首次部署时间锚点。
"""
from __future__ import annotations

from core.database import db
from services.audit_log import append_audit_log


async def ensure_deployment_audit_log() -> None:
    coll = db.get_collection("audit_logs")
    n = await coll.count_documents({})
    if n > 0:
        return
    await append_audit_log(
        category="system",
        action="系统部署",
        username=None,
        client_ip="127.0.0.1",
        user_agent="bootstrap",
        detail={
            "message": "系统初始化/首次部署时间锚点",
        },
        summary="系统部署完成（初始化审计锚点）",
    )
