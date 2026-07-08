"""操作员 MITM 代理会话管理与工具包下载。"""
from __future__ import annotations

import io
import logging
import zipfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket
from fastapi.responses import Response
from pydantic import BaseModel, Field

from core.config import settings
from core.security import decode_access_token
from deps.auth import require_console_user
from services.audit_log import audit_operation
from services.operator_mitm_lane import run_operator_mitm_connection
from services.operator_mitm_store import operator_mitm_store
from services.ws_hub import hub

from routers.admin_common import operator_mitm_proxy_source_dir
from services.routing_config import get_routing_rules

router = APIRouter()

_MITM_README_TXT = """使用说明
========

1. 解压后 cd 到与 operator_mitm_proxy 同级的目录
2. 安装依赖（首次）：
     python3 -m pip install -r operator_mitm_proxy/requirements.txt
3. 粘贴控制台「启动命令」执行（末尾 -k 勿删）：
     python3 -m operator_mitm_proxy --ws "wss://..." -k
4. 首次运行后在 cert/ 下生成根证书，将 cert.pem 导入系统信任
5. 系统代理设为 127.0.0.1:9080（默认端口）

直出分流：解压后根目录已有 direct_routing.json（默认 enabled=true）。
         全部走 Agent 则改 enabled 为 false 后重启代理。

排错：
  • CERTIFICATE_VERIFY_FAILED → 命令末尾加 -k
  • No module named ... → 模块名须为 operator_mitm_proxy，在其上级目录执行
  • WebSocket 4404 → 会话过期，重新创建
  • 删 cert/ 后重跑会生成新 CA，需重新导入
"""
logger = logging.getLogger(__name__)


class OperatorMitmSessionCreate(BaseModel):
    agent_id: str = Field(..., description="在线 Agent ID")
    in_tab_context: bool = Field(
        False,
        description=(
            "默认 False：扩展 service worker 直接 fetch（含 Cookie、从受害者 IP 发出），"
            "比页内 executeScript 快 5-10 倍且无需额外标签；"
            "极少数严格站点可切 True 走页内 fetch 保持 same-origin Sec-Fetch 头"
        ),
    )
    ttl_sec: int = Field(3600, ge=300, le=86400)


@router.post("/operator-mitm/session")
async def operator_mitm_create_session(
    body: OperatorMitmSessionCreate,
    request: Request,
    username: str = Depends(require_console_user),
):
    agent_id = str(body.agent_id or "").strip()
    if not agent_id:
        raise HTTPException(status_code=400, detail="agent_id 无效")
    if not hub.agent_connected(agent_id):
        raise HTTPException(status_code=400, detail="agent 未在线")
    sid = await operator_mitm_store.create(
        username=username,
        agent_id=agent_id,
        in_tab_context=bool(body.in_tab_context),
        ttl_sec=int(body.ttl_sec),
    )
    api = settings.API_V1_PREFIX.rstrip("/")
    ws_hint = f"wss://<控制台主机>{api}/admin/operator-mitm/ws/{sid}?token=<登录JWT>"
    await audit_operation(
        username=username,
        request=request,
        action="创建MITM会话",
        summary=f"{username} 创建 MITM 代理会话 agent={agent_id}",
        detail={"agent_id": agent_id, "session_prefix": sid[:8]},
    )
    return {
        "ok": True,
        "session_id": sid,
        "agent_id": agent_id,
        "websocket_path": f"{api}/admin/operator-mitm/ws/{sid}",
        "websocket_url_hint": ws_hint,
        "in_tab_context": bool(body.in_tab_context),
        "note": "本机运行 python3 -m operator_mitm_proxy；默认根证书路径为 <cwd>/cert/cert.pem（见工具包 MITM-操作说明.txt）。",
    }


@router.get("/operator-mitm/toolkit.zip")
async def download_operator_mitm_toolkit_zip(
    _u: str = Depends(require_console_user),
):
    """打包 operator_mitm_proxy 目录 + 操作说明，供操作员解压后在本机运行（需登录控制台）。"""
    src = operator_mitm_proxy_source_dir()
    if not src or not src.is_dir():
        raise HTTPException(status_code=404, detail="operator_mitm_proxy 源码目录不可用（部署镜像是否已 COPY 该目录？）")
    routing_rules = await get_routing_rules()
    import json as _json
    routing_json = _json.dumps(routing_rules, indent=2, ensure_ascii=False).encode("utf-8")
    skip_names = {"bundled_direct_routing.json", "direct_routing.example.json"}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("MITM-操作说明.txt", _MITM_README_TXT.encode("utf-8"))
        zf.writestr("operator_mitm_proxy/builtin_routes.json", routing_json)
        for p in src.rglob("*"):
            if not p.is_file():
                continue
            if "__pycache__" in p.parts or p.suffix == ".pyc":
                continue
            if p.name in skip_names or p.name == "builtin_routes.json":
                continue
            arc = Path("operator_mitm_proxy") / p.relative_to(src)
            zf.write(p, arc.as_posix())
    buf.seek(0)
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="operator-toolkit.zip"'
        },
    )


@router.websocket("/operator-mitm/ws/{session_id}")
async def operator_mitm_websocket(websocket: WebSocket, session_id: str):
    await websocket.accept()
    token = str(websocket.query_params.get("token") or "").strip()
    ws_ok = False
    username: Optional[str] = None
    if settings.ADMIN_WS_SECRET and token == settings.ADMIN_WS_SECRET:
        ws_ok = True
        username = "admin_ws_secret"
    elif token:
        payload = decode_access_token(token)
        if payload and payload.get("sub"):
            ws_ok = True
            username = str(payload.get("sub"))
    if not ws_ok or not username:
        await websocket.close(code=4401)
        return
    sess = await operator_mitm_store.get(session_id)
    if not sess:
        await websocket.close(code=4404)
        return
    if sess.get("username") != username:
        await websocket.close(code=4403)
        return
    agent_id = str(sess.get("agent_id") or "")
    in_tab = bool(sess.get("in_tab_context", True))
    logger.info("operator_mitm ws connected user=%s agent=%s", username, agent_id)
    await run_operator_mitm_connection(
        websocket,
        session_id=session_id,
        agent_id=agent_id,
        in_tab=in_tab,
    )
    logger.info("operator_mitm ws disconnected session=%s", session_id[:12])
