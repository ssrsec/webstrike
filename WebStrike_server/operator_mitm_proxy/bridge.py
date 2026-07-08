"""经 WebSocket 与 C2 桥接，由 Agent 扩展代发 fetch（同步客户端）。"""
from __future__ import annotations

import json
import threading
import uuid
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect


class SyncBridge:
    def __init__(self, ws_url: str, insecure_tls: bool = False) -> None:
        self._send_lock = threading.Lock()
        self._pending_lock = threading.Lock()
        self._pending: dict[str, tuple[threading.Event, dict[str, Any]]] = {}
        self._closed = False
        self._reader_alive = threading.Event()
        self._reader_alive.set()

        import ssl as ssl_mod

        ssl_ctx: ssl_mod.SSLContext | None = None
        if ws_url.startswith("wss://"):
            ssl_ctx = ssl_mod.create_default_context()
            if insecure_tls:
                ssl_ctx.check_hostname = False
                ssl_ctx.verify_mode = ssl_mod.CERT_NONE

        connect_kw: dict[str, Any] = {
            "open_timeout": 30,
            "max_size": 128 * 1024 * 1024,
        }
        if ws_url.startswith("wss://"):
            connect_kw["ssl"] = ssl_ctx
        self._ws = connect(ws_url, **connect_kw)
        self._t = threading.Thread(target=self._recv_loop, daemon=True)
        self._t.start()

    def close(self) -> None:
        self._closed = True
        self._reader_alive.clear()
        try:
            self._ws.close()
        except Exception:
            pass

    def _fail_all_pending(self, err: str) -> None:
        with self._pending_lock:
            for _rid, (ev, box) in list(self._pending.items()):
                box.clear()
                box.update({"ok": False, "error": err, "rid": _rid})
                ev.set()

    def _recv_loop(self) -> None:
        while self._reader_alive.is_set() and not self._closed:
            try:
                raw = self._ws.recv()
            except ConnectionClosed:
                self._closed = True
                self._fail_all_pending(
                    "ws_closed (若关闭码 4404：会话 ID 无效或已过期；请重新「创建 MITM 会话」或检查 JWT 是否过期)"
                )
                break
            except Exception:
                self._closed = True
                self._fail_all_pending("ws_recv_error")
                break
            if raw is None:
                continue
            if isinstance(raw, bytes):
                try:
                    text = raw.decode("utf-8")
                except UnicodeDecodeError:
                    continue
            else:
                text = str(raw)
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue
            rid = str(data.get("rid") or "")
            if not rid:
                continue
            with self._pending_lock:
                if rid in self._pending:
                    ev, box = self._pending[rid]
                    box.clear()
                    box.update(data)
                    ev.set()

    def fetch(
        self,
        *,
        method: str,
        url: str,
        headers: dict[str, str],
        body_b64: str,
        max_bytes: int = 64 << 20,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        rid = str(uuid.uuid4())
        ev = threading.Event()
        box: dict[str, Any] = {}
        with self._pending_lock:
            self._pending[rid] = (ev, box)
        try:
            payload = {
                "op": "fetch",
                "rid": rid,
                "method": method,
                "url": url,
                "headers": headers,
                "body_b64": body_b64,
                "max_response_bytes": max_bytes if max_bytes > 0 else 64 << 20,
            }
            if extra:
                payload.update(extra)
            with self._send_lock:
                try:
                    self._ws.send(json.dumps(payload))
                except ConnectionClosed as ex:
                    self._closed = True
                    code = ex.rcvd.code if ex.rcvd else None
                    hint = (
                        " (关闭码 4404：会话不存在或已过期；JWT 过期也会无法建连)"
                        if code == 4404
                        else ""
                    )
                    return {
                        "ok": False,
                        "error": f"ws_closed code={code}{hint}",
                        "rid": rid,
                    }
            if not ev.wait(65):
                return {"ok": False, "error": "fetch timeout", "rid": rid}
            return dict(box)
        finally:
            with self._pending_lock:
                self._pending.pop(rid, None)


class SyncBridgePool:
    """
    多条到 C2 的 WebSocket 轮询发送，减轻单连接上「大回包帧」阻塞 recv、拖死其它 rid 的问题。
    须配合服务端同 session 多连接并联（共享 worker 池）。
    """

    def __init__(self, ws_url: str, *, n: int = 2, insecure_tls: bool = False) -> None:
        n = max(1, int(n))
        self._bridges = [SyncBridge(ws_url, insecure_tls=insecure_tls) for _ in range(n)]
        self._rr = 0
        self._pick_lock = threading.Lock()

    def fetch(
        self,
        *,
        method: str,
        url: str,
        headers: dict[str, str],
        body_b64: str,
        max_bytes: int = 64 << 20,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self._pick_lock:
            b = self._bridges[self._rr % len(self._bridges)]
            self._rr += 1
        return b.fetch(
            method=method,
            url=url,
            headers=headers,
            body_b64=body_b64,
            max_bytes=max_bytes,
            extra=extra,
        )

    def close(self) -> None:
        for b in self._bridges:
            b.close()


def merge_ws_token(ws_url: str, token: str) -> str:
    if not token.strip():
        return ws_url
    u = urlparse(ws_url)
    q = parse_qs(u.query, keep_blank_values=True)
    if not any(q.get("token")):
        q["token"] = [token]
        new_q = urlencode(q, doseq=True)
        return urlunparse(
            (u.scheme, u.netloc, u.path, u.params, new_q, u.fragment)
        )
    return ws_url
