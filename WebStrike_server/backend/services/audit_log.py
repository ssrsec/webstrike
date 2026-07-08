"""
控制台审计日志：在登录/注销、改密及选定业务接口处显式写入；不记录普通列表/详情查询。
"""
from __future__ import annotations

import json
import re
import time
from typing import Any, Optional, TYPE_CHECKING

from core.database import db

if TYPE_CHECKING:
    from starlette.requests import Request


def _now_ts() -> float:
    return time.time()


async def append_audit_log(
    *,
    category: str,
    action: str,
    username: Optional[str],
    client_ip: str,
    user_agent: str,
    detail: dict[str, Any],
    summary: str,
) -> None:
    """追加一条审计记录（失败静默，避免影响主流程）。"""
    try:
        coll = db.get_collection("audit_logs")
        await coll.insert_one(
            {
                "created_at": _now_ts(),
                "category": category,
                "action": action,
                "username": username,
                "client_ip": client_ip or "",
                "user_agent": (user_agent or "")[:2000],
                "detail": detail,
                "summary": summary[:4000],
            }
        )
    except Exception as e:
        print(f"audit_log 写入失败: {e}")


async def list_audit_logs(
    *,
    q: str,
    page: int,
    page_size: int,
) -> tuple[list[dict[str, Any]], int]:
    coll = db.get_collection("audit_logs")
    filt: dict[str, Any] = {}
    qq = (q or "").strip()
    if qq:
        safe = re.escape(qq)
        filt["$or"] = [
            {"summary": {"$regex": safe, "$options": "i"}},
            {"username": {"$regex": safe, "$options": "i"}},
            {"action": {"$regex": safe, "$options": "i"}},
            {"category": {"$regex": safe, "$options": "i"}},
            {"client_ip": {"$regex": safe, "$options": "i"}},
        ]
    total = await coll.count_documents(filt)
    skip = max(0, (page - 1) * page_size)
    cursor = (
        coll.find(filt).sort("created_at", -1).skip(skip).limit(min(page_size, 200))
    )
    items: list[dict[str, Any]] = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        items.append(doc)
    return items, total


def client_ip_from_request(request: "Request") -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host or ""
    return ""


def truncate_json(obj: Any, max_len: int = 6000) -> str:
    try:
        s = json.dumps(obj, ensure_ascii=False, default=str)
    except Exception:
        s = str(obj)
    if len(s) > max_len:
        return s[: max_len - 12] + "…(已截断)"
    return s


async def audit_operation(
    *,
    username: str,
    request: "Request",
    action: str,
    summary: str,
    detail: Optional[dict[str, Any]] = None,
    category: str = "operation",
) -> None:
    """业务类操作审计（需传入当前控制台用户名与 Request）。"""
    await append_audit_log(
        category=category,
        action=action,
        username=username,
        client_ip=client_ip_from_request(request),
        user_agent=(request.headers.get("user-agent") or "")[:2000],
        detail=detail or {},
        summary=summary[:4000],
    )


async def clear_all_audit_logs(
    *,
    operator_username: str,
    client_ip: str,
    user_agent: str,
) -> int:
    """删除全部审计记录，并写入一条「清空」记录（由调用方先计数再删）。"""
    coll = db.get_collection("audit_logs")
    deleted = await coll.count_documents({})
    await coll.delete_many({})
    await append_audit_log(
        category="audit_management",
        action="清空审计日志",
        username=operator_username,
        client_ip=client_ip,
        user_agent=user_agent,
        detail={
            "deleted_count": deleted,
            "message": f"操作者 {operator_username} 一键清空审计日志，删除 {deleted} 条历史记录",
        },
        summary=f"{operator_username} 清空审计日志，删除 {deleted} 条",
    )
    return deleted
