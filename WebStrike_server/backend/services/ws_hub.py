"""
WebSocket 中枢：Agent 长连接、操作员会话、HTTP 代理请求等待
"""
from __future__ import annotations

import asyncio
import uuid
from typing import Any, Dict, Optional

from starlette.websockets import WebSocket


class WSHub:
    """单例式 Hub（模块级 hub 实例）。"""

    def __init__(self) -> None:
        self._agents: Dict[str, list] = {}
        self._operators: Dict[str, WebSocket] = {}
        self._proxy_futures: Dict[str, asyncio.Future] = {}
        self._cookie_futures: Dict[str, asyncio.Future] = {}
        self._header_futures: Dict[str, asyncio.Future] = {}
        self._storage_futures: Dict[str, asyncio.Future] = {}
        self._realtime_futures: Dict[str, asyncio.Future] = {}
        self._lock = asyncio.Lock()
        self._ws_send_locks: Dict[int, asyncio.Lock] = {}
        self._agent_send_rr: Dict[str, int] = {}

    async def add_agent_ws(self, agent_id: str, ws: WebSocket) -> None:
        async with self._lock:
            self._agents.setdefault(agent_id, []).append(ws)
            self._ws_send_locks[id(ws)] = asyncio.Lock()

    async def remove_agent_ws(self, agent_id: str, ws: WebSocket) -> None:
        async with self._lock:
            lst = self._agents.get(agent_id)
            if lst is not None:
                try:
                    lst.remove(ws)
                except ValueError:
                    pass
                if not lst:
                    del self._agents[agent_id]
                    self._agent_send_rr.pop(agent_id, None)
            self._ws_send_locks.pop(id(ws), None)

    async def set_operator(self, agent_id: str, ws: WebSocket) -> None:
        async with self._lock:
            self._operators[agent_id] = ws

    async def remove_operator(self, agent_id: str, ws: WebSocket) -> None:
        async with self._lock:
            if self._operators.get(agent_id) is ws:
                del self._operators[agent_id]

    async def send_to_agent(self, agent_id: str, message: Dict[str, Any]) -> bool:
        async with self._lock:
            lst = self._agents.get(agent_id)
            if not lst:
                return False
            n = len(lst)
            start = self._agent_send_rr.get(agent_id, 0)
            self._agent_send_rr[agent_id] = start + 1
            ordered = [lst[(start + i) % n] for i in range(n)]
        for ws in ordered:
            send_lock = self._ws_send_locks.get(id(ws))
            if send_lock is None:
                continue
            async with send_lock:
                try:
                    await ws.send_json(message)
                    return True
                except Exception:
                    continue
        return False

    async def request_via_agent(
        self,
        agent_id: str,
        envelope: Dict[str, Any],
        timeout: float = 120.0,
    ) -> Dict[str, Any]:
        request_id = str(uuid.uuid4())
        msg = {**envelope, "type": "proxy_request", "request_id": request_id}
        loop = asyncio.get_event_loop()
        fut: asyncio.Future = loop.create_future()
        self._proxy_futures[request_id] = fut
        try:
            ok = await self.send_to_agent(agent_id, msg)
            if not ok:
                return {"success": False, "error": "agent_ws_offline"}
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            return {"success": False, "error": "proxy_timeout"}
        finally:
            self._proxy_futures.pop(request_id, None)

    def resolve_proxy(self, request_id: str, data: Dict[str, Any]) -> None:
        fut = self._proxy_futures.get(request_id)
        if fut and not fut.done():
            fut.set_result(data)

    async def request_cookies_from_agent(
        self,
        agent_id: str,
        timeout: float = 30.0,
    ) -> Dict[str, Any]:
        """经 WebSocket 向在线 Agent 索取最新 Cookie 列表（即时）。"""
        request_id = str(uuid.uuid4())
        msg = {"type": "cookies_request", "request_id": request_id}
        loop = asyncio.get_event_loop()
        fut: asyncio.Future = loop.create_future()
        self._cookie_futures[request_id] = fut
        try:
            ok = await self.send_to_agent(agent_id, msg)
            if not ok:
                return {"success": False, "error": "agent_ws_offline", "cookies": []}
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            return {"success": False, "error": "cookies_timeout", "cookies": []}
        finally:
            self._cookie_futures.pop(request_id, None)

    def resolve_cookies(self, request_id: str, data: Dict[str, Any]) -> None:
        fut = self._cookie_futures.get(request_id)
        if fut and not fut.done():
            fut.set_result(data)

    async def request_headers_from_agent(
        self,
        agent_id: str,
        target_url: Optional[str] = None,
        timeout: float = 30.0,
    ) -> Dict[str, Any]:
        """经 WebSocket 向在线 Agent 索取最近捕获到的请求头。"""
        request_id = str(uuid.uuid4())
        msg: Dict[str, Any] = {"type": "headers_request", "request_id": request_id}
        if target_url:
            msg["target_url"] = target_url
        loop = asyncio.get_event_loop()
        fut: asyncio.Future = loop.create_future()
        self._header_futures[request_id] = fut
        try:
            ok = await self.send_to_agent(agent_id, msg)
            if not ok:
                return {"success": False, "error": "agent_ws_offline", "request_headers": {}}
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            return {"success": False, "error": "headers_timeout", "request_headers": {}}
        finally:
            self._header_futures.pop(request_id, None)

    def resolve_headers(self, request_id: str, data: Dict[str, Any]) -> None:
        fut = self._header_futures.get(request_id)
        if fut and not fut.done():
            fut.set_result(data)

    async def request_storage_from_agent(
        self,
        agent_id: str,
        tab_id: Optional[int] = None,
        origin_url: Optional[str] = None,
        storage_type: str = "both",
        timeout: float = 20.0,
    ) -> Dict[str, Any]:
        """经 WebSocket 向在线 Agent 索取指定 tab 的 local/session storage。"""
        request_id = str(uuid.uuid4())
        msg: Dict[str, Any] = {"type": "storage_request", "request_id": request_id, "storage_type": storage_type}
        if tab_id is not None:
            msg["tab_id"] = int(tab_id)
        if origin_url:
            msg["origin_url"] = origin_url
        loop = asyncio.get_event_loop()
        fut: asyncio.Future = loop.create_future()
        self._storage_futures[request_id] = fut
        try:
            ok = await self.send_to_agent(agent_id, msg)
            if not ok:
                return {"success": False, "error": "agent_ws_offline", "storage": {}}
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            return {"success": False, "error": "storage_timeout", "storage": {}}
        finally:
            self._storage_futures.pop(request_id, None)

    def resolve_storage(self, request_id: str, data: Dict[str, Any]) -> None:
        fut = self._storage_futures.get(request_id)
        if fut and not fut.done():
            fut.set_result(data)

    async def request_realtime(
        self,
        agent_id: str,
        cmd: str,
        payload: Optional[Dict[str, Any]] = None,
        timeout: float = 18.0,
    ) -> Dict[str, Any]:
        """经 Agent WebSocket 下发 realtime_command 并等待同 command_id 的 realtime_result（供 HTTP 管理端拉标签页等）。"""
        command_id = str(uuid.uuid4())
        from services.agent_lexicon import encode_rt_cmd
        msg: Dict[str, Any] = {
            "type": "realtime_command",
            "command_id": command_id,
            "cmd": encode_rt_cmd(cmd),
            "payload": payload or {},
        }
        loop = asyncio.get_event_loop()
        fut: asyncio.Future = loop.create_future()
        self._realtime_futures[command_id] = fut
        try:
            ok = await self.send_to_agent(agent_id, msg)
            if not ok:
                return {"ok": False, "error": "agent_ws_offline"}
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            return {"ok": False, "error": "realtime_timeout"}
        finally:
            self._realtime_futures.pop(command_id, None)

    def resolve_realtime(self, command_id: str, data: Dict[str, Any]) -> None:
        if not command_id:
            return
        fut = self._realtime_futures.get(command_id)
        if fut and not fut.done():
            fut.set_result(data)

    async def forward_to_operator(self, agent_id: str, message: Dict[str, Any]) -> None:
        async with self._lock:
            ws = self._operators.get(agent_id)
        if ws is None:
            return
        try:
            await ws.send_json(message)
        except Exception:
            pass

    def agent_connected(self, agent_id: str) -> bool:
        return bool(self._agents.get(agent_id))

    def has_operator_waiting(self, agent_id: str) -> bool:
        """检查是否有操作员在等待该 agent 的 WebSocket 连接（用于实时控制）。"""
        return agent_id in self._operators


hub = WSHub()
