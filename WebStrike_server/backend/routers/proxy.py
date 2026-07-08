"""
代理节点管理 API
"""
import uuid
import re
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from core.database import db
from core.config import settings
from models.schemas import (
    ProxyNodeCreate,
    ProxyNodeEnsureRequest,
    ProxyNodeUpdate,
    ProxyNodeInfo,
    ProxyNodeListPage,
)
from services.proxy_node_manager import manager
from services.ws_hub import hub
from deps.auth import require_console_user
from services.audit_log import audit_operation

router = APIRouter(prefix="/proxy", tags=["Proxy"])


def _node_to_info(doc: dict) -> ProxyNodeInfo:
    return ProxyNodeInfo(
        node_id=doc["node_id"],
        port=doc["port"],
        agent_id=doc["agent_id"],
        listen_host=doc.get("listen_host", "0.0.0.0"),
        enabled=doc.get("enabled", True),
        auth_user=doc.get("auth_user"),
        created_at=doc.get("created_at", 0),
        stats=doc.get("stats", {}),
        agent_ws_online=hub.agent_connected(doc["agent_id"]),
    )


async def _pick_free_proxy_port(listen_host: str) -> int:
    coll = db.get_collection("proxy_nodes")
    docs = await coll.find({"listen_host": listen_host}, {"port": 1}).to_list(length=2000)
    used = {int(d["port"]) for d in docs if d.get("port") is not None}
    for p in range(31000, 32000):
        if p not in used:
            return p
    raise HTTPException(
        status_code=500, detail="暂无可用代理端口（31000–31999 已被占用）"
    )


async def _insert_proxy_node_doc(body: ProxyNodeCreate) -> dict:
    """插入代理节点文档并 reload（不含审计）。"""
    coll = db.get_collection("proxy_nodes")
    existing = await coll.find_one({"port": body.port, "listen_host": body.listen_host})
    if existing:
        raise HTTPException(status_code=400, detail="该监听地址与端口已存在")
    agents = db.get_collection("agents")
    ag = await agents.find_one({"agent_id": body.agent_id})
    if not ag:
        raise HTTPException(status_code=404, detail="Agent 不存在")

    node_id = str(uuid.uuid4())
    now = datetime.now().timestamp()
    doc = {
        "node_id": node_id,
        "port": body.port,
        "agent_id": body.agent_id,
        "listen_host": body.listen_host,
        "enabled": body.enabled,
        "auth_user": body.auth_user,
        "auth_password": body.auth_password,
        "created_at": now,
        "stats": {"request_count": 0, "bytes_in": 0, "bytes_out": 0},
    }
    await coll.insert_one(doc)
    await manager.reload()
    return doc


@router.post("/nodes/ensure", response_model=ProxyNodeInfo)
async def ensure_proxy_node_for_agent(
    body: ProxyNodeEnsureRequest,
    request: Request,
    username: str = Depends(require_console_user),
):
    """
    若该 Agent 已有启用的代理节点则直接返回其中一个；
    否则在 listen_host 上自动挑选空闲端口并创建节点。
    """
    coll = db.get_collection("proxy_nodes")
    agents = db.get_collection("agents")
    if not await agents.find_one({"agent_id": body.agent_id}):
        raise HTTPException(status_code=404, detail="Agent 不存在")
    existing = await coll.find_one(
        {"agent_id": body.agent_id, "enabled": True, "listen_host": body.listen_host}
    )
    if not existing:
        existing = await coll.find_one({"agent_id": body.agent_id, "enabled": True})
    if existing:
        return _node_to_info(existing)

    port = await _pick_free_proxy_port(body.listen_host)
    create_body = ProxyNodeCreate(
        port=port,
        agent_id=body.agent_id,
        listen_host=body.listen_host,
        enabled=True,
    )
    doc = await _insert_proxy_node_doc(create_body)
    await audit_operation(
        username=username,
        request=request,
        action="创建代理节点",
        summary=f"{username} 为 Agent {body.agent_id} 自动创建 HTTP 代理节点 {doc['node_id']}:{doc['port']}",
        detail={
            "node_id": doc["node_id"],
            "agent_id": body.agent_id,
            "listen_host": body.listen_host,
            "port": doc["port"],
        },
    )
    return _node_to_info(doc)


@router.get("/nodes/{node_id}/operator-connection")
async def operator_proxy_connection(
    node_id: str,
    connect_host: Optional[str] = Query(
        None,
        description="覆盖操作员浏览器连接代理使用的主机（默认同节点 listen 或 OPERATOR_PROXY_HOST）",
    ),
):
    """供控制台/扩展组装代理：返回操作员机器应连接的主机、端口与认证。"""
    coll = db.get_collection("proxy_nodes")
    node = await coll.find_one({"node_id": node_id})
    if not node:
        raise HTTPException(status_code=404, detail="节点不存在")
    listen = (node.get("listen_host") or "0.0.0.0").strip()
    if connect_host and connect_host.strip():
        phost = connect_host.strip()
    elif listen and listen not in ("0.0.0.0", "::"):
        phost = listen
    else:
        phost = settings.OPERATOR_PROXY_HOST
    return {
        "host": phost,
        "port": int(node["port"]),
        "scheme": "http",
        "auth_user": node.get("auth_user"),
        "auth_password": node.get("auth_password"),
        "node_id": node_id,
    }


@router.get("/nodes", response_model=ProxyNodeListPage)
async def list_proxy_nodes(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    q: str = Query("", max_length=96, description="按 agent_id / listen_host / auth_user 模糊搜索"),
):
    coll = db.get_collection("proxy_nodes")
    kw = (q or "").strip()
    filt = {}
    if kw:
        safe = {"$regex": re.escape(kw), "$options": "i"}
        filt = {
            "$or": [
                {"agent_id": safe},
                {"listen_host": safe},
                {"auth_user": safe},
            ]
        }
    total = await coll.count_documents(filt)
    skip = (page - 1) * page_size
    docs = await (
        coll.find(filt)
        .sort("created_at", -1)
        .skip(skip)
        .limit(page_size)
        .to_list(length=page_size)
    )
    return ProxyNodeListPage(
        items=[_node_to_info(d) for d in docs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/nodes", response_model=ProxyNodeInfo)
async def create_proxy_node(
    body: ProxyNodeCreate,
    request: Request,
    username: str = Depends(require_console_user),
):
    doc = await _insert_proxy_node_doc(body)
    await audit_operation(
        username=username,
        request=request,
        action="新增代理节点",
        summary=f"{username} 创建 HTTP 代理节点 {doc['node_id']}（{body.listen_host}:{body.port} → Agent {body.agent_id}）",
        detail={
            "node_id": doc["node_id"],
            "agent_id": body.agent_id,
            "listen_host": body.listen_host,
            "port": body.port,
            "enabled": body.enabled,
        },
    )
    return _node_to_info(doc)


@router.patch("/nodes/{node_id}", response_model=ProxyNodeInfo)
async def update_proxy_node(
    node_id: str,
    body: ProxyNodeUpdate,
    request: Request,
    username: str = Depends(require_console_user),
):
    coll = db.get_collection("proxy_nodes")
    doc = await coll.find_one({"node_id": node_id})
    if not doc:
        raise HTTPException(status_code=404, detail="节点不存在")
    update = {k: v for k, v in body.model_dump(exclude_unset=True).items()}
    if "agent_id" in update and update["agent_id"]:
        ag = await db.get_collection("agents").find_one({"agent_id": update["agent_id"]})
        if not ag:
            raise HTTPException(status_code=404, detail="Agent 不存在")
    if update:
        await coll.update_one({"node_id": node_id}, {"$set": update})
    doc = await coll.find_one({"node_id": node_id})
    await manager.reload()
    patch = body.model_dump(exclude_unset=True)
    if patch.get("auth_password"):
        patch = {**patch, "auth_password": "[已省略]"}
    await audit_operation(
        username=username,
        request=request,
        action="更新代理节点",
        summary=f"{username} 更新代理节点 {node_id}",
        detail={"node_id": node_id, "patch": patch},
    )
    return _node_to_info(doc)


@router.delete("/nodes/{node_id}")
async def delete_proxy_node(
    node_id: str,
    request: Request,
    username: str = Depends(require_console_user),
):
    coll = db.get_collection("proxy_nodes")
    r = await coll.delete_one({"node_id": node_id})
    if r.deleted_count == 0:
        raise HTTPException(status_code=404, detail="节点不存在")
    await manager.reload()
    await audit_operation(
        username=username,
        request=request,
        action="删除代理节点",
        summary=f"{username} 删除代理节点 {node_id}",
        detail={"node_id": node_id},
    )
    return {"success": True}


@router.post("/nodes/reload")
async def reload_proxy_nodes(
    request: Request,
    username: str = Depends(require_console_user),
):
    await manager.reload()
    await audit_operation(
        username=username,
        request=request,
        action="重载代理节点",
        summary=f"{username} 手动重载代理节点进程",
        detail={},
    )
    return {"success": True}
