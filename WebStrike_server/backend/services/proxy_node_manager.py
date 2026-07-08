"""
代理节点：从 MongoDB 加载配置，启动/停止 TCP 监听。
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from core.database import db
from services.ws_hub import hub
from services.http_proxy import handle_proxy_client

logger = logging.getLogger(__name__)


class ProxyNodeManager:
    def __init__(self) -> None:
        self._servers: List[asyncio.base_events.Server] = []
        self._lock = asyncio.Lock()

    async def reload(self) -> None:
        async with self._lock:
            for srv in self._servers:
                srv.close()
            await asyncio.gather(
                *[s.wait_closed() for s in self._servers],
                return_exceptions=True,
            )
            self._servers.clear()

            coll = db.get_collection("proxy_nodes")
            nodes = await coll.find({"enabled": True}).to_list(length=500)
            for node in nodes:
                await self._start_node(node)

    async def stop_all(self) -> None:
        async with self._lock:
            for srv in self._servers:
                srv.close()
            await asyncio.gather(
                *[s.wait_closed() for s in self._servers],
                return_exceptions=True,
            )
            self._servers.clear()

    async def _start_node(self, node: Dict[str, Any]) -> None:
        node_id = node.get("node_id")
        agent_id = node.get("agent_id")
        port = int(node.get("port", 0))
        host = node.get("listen_host") or "0.0.0.0"
        if not agent_id or port <= 0:
            logger.warning("skip invalid proxy node %s", node_id)
            return

        auth_user = node.get("auth_user") or None
        auth_password = node.get("auth_password") or None

        async def forward(envelope: Dict[str, Any]) -> Dict[str, Any]:
            return await hub.request_via_agent(agent_id, envelope, timeout=120.0)

        async def on_stats(bin_in: int, bin_out: int) -> None:
            coll = db.get_collection("proxy_nodes")
            await coll.update_one(
                {"node_id": node_id},
                {
                    "$inc": {
                        "stats.request_count": 1,
                        "stats.bytes_in": bin_in,
                        "stats.bytes_out": bin_out,
                    },
                    "$set": {"stats.last_request_at": datetime.now().timestamp()},
                },
            )

        async def client_cb(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            await handle_proxy_client(
                reader,
                writer,
                agent_id=agent_id,
                auth_user=auth_user,
                auth_password=auth_password,
                forward=forward,
                on_stats=on_stats,
            )

        try:
            srv = await asyncio.start_server(client_cb, host=host, port=port)
            self._servers.append(srv)
            logger.info("proxy node listening %s:%s -> agent %s", host, port, agent_id)
        except OSError as e:
            logger.error("bind %s:%s failed: %s", host, port, e)


manager = ProxyNodeManager()
