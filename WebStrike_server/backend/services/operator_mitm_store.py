"""
操作员本机 MITM 代理会话：持久化在 MongoDB，多 Gunicorn/Uvicorn worker 共享同一会话，
避免 WebSocket 落到另一进程时 get(session_id) 为空（4404）。

WebSocket 断开不删除会话，仅依赖 TTL（touch 续期）；代理可断线重连直至过期。
"""
from __future__ import annotations

import secrets
import time
from typing import Any, Dict, Optional

from pymongo.errors import DuplicateKeyError

from core.database import db

_COLLECTION = "operator_mitm_sessions"


class OperatorMitmSessionStore:
    def __init__(self) -> None:
        # 高并发 MITM 下每个请求 touch 一次 Mongo 会明显拖慢整条链路；按会话节流续期即可。
        self._last_touch_mono: Dict[str, float] = {}

    def _coll(self):
        return db.get_collection(_COLLECTION)

    async def create(
        self,
        *,
        username: str,
        agent_id: str,
        in_tab_context: bool,
        ttl_sec: int = 3600,
    ) -> str:
        now = int(time.time())
        ttl = max(300, min(int(ttl_sec), 86400))
        exp = now + ttl
        for _ in range(8):
            sid = secrets.token_urlsafe(18)
            try:
                await self._coll().insert_one(
                    {
                        "_id": sid,
                        "username": username,
                        "agent_id": agent_id,
                        "in_tab_context": bool(in_tab_context),
                        "created_at": now,
                        "expire_at": exp,
                    }
                )
                return sid
            except DuplicateKeyError:
                continue
        raise RuntimeError("operator_mitm: failed to allocate session id")

    async def get(self, session_id: str) -> Optional[Dict[str, Any]]:
        now = int(time.time())
        col = self._coll()
        doc = await col.find_one({"_id": session_id})
        if not doc:
            return None
        exp = int(doc.get("expire_at") or 0)
        if exp <= now:
            await col.delete_one({"_id": session_id})
            return None
        return {
            "username": doc["username"],
            "agent_id": doc["agent_id"],
            "in_tab_context": bool(doc.get("in_tab_context", True)),
            "created_at": int(doc.get("created_at") or 0),
            "expire_at": exp,
        }

    async def touch(self, session_id: str, ttl_sec: int = 3600) -> None:
        now = int(time.time())
        exp = now + max(300, min(int(ttl_sec), 86400))
        await self._coll().update_one(
            {"_id": session_id},
            {"$set": {"expire_at": exp}},
        )

    async def touch_throttled(
        self,
        session_id: str,
        *,
        ttl_sec: int = 3600,
        min_interval_sec: float = 45.0,
    ) -> None:
        """与 touch 相同语义，但在 min_interval_sec 内最多写库一次（多 worker 各有一份节流表，可接受偶发双写）。"""
        mono = time.monotonic()
        last = self._last_touch_mono.get(session_id, 0.0)
        if mono - last < min_interval_sec:
            return
        self._last_touch_mono[session_id] = mono
        await self.touch(session_id, ttl_sec=ttl_sec)

    async def delete(self, session_id: str) -> None:
        await self._coll().delete_one({"_id": session_id})


operator_mitm_store = OperatorMitmSessionStore()
