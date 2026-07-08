"""Admin：Agent 查询、列表、Beacon/备注、浏览器标签页任务"""
import re
import uuid
from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from core.config import settings
from core.database import db
from deps.auth import require_console_user
from models.domain import TaskAction as DomainTaskAction, TaskStatus as DomainTaskStatus
from models.domain import TaskDocument
from models.schemas import (
    AgentBeaconPatch,
    AgentInfo,
    AgentListPage,
    AgentRemarkPatch,
    TaskAction,
)
from services.audit_log import audit_operation
from services.task_plan import build_plan_payload

from routers.admin_common import _SORT_FIELDS, _doc_to_agent_info, _tabs_list_from_vault_doc

router = APIRouter()


@router.get("/agents/lookup", response_model=List[AgentInfo])
async def lookup_agents(
    q: str = Query("", max_length=96, description="匹配 agent_id 子串；空则按最近心跳返回"),
    limit: int = Query(80, ge=1, le=200),
):
    """下拉框、远程搜索：避免一次加载全部 Agent。"""
    try:
        agents_collection = db.get_collection("agents")
        current_time = datetime.now().timestamp()
        timeout_threshold = settings.AGENT_HEARTBEAT_TIMEOUT
        qt = q.strip()
        if qt:
            cursor = (
                agents_collection.find(
                    {"agent_id": {"$regex": re.escape(qt), "$options": "i"}}
                )
                .sort("last_seen", -1)
                .limit(limit)
            )
        else:
            cursor = agents_collection.find({}).sort("last_seen", -1).limit(limit)
        docs = await cursor.to_list(length=limit)
        return [_doc_to_agent_info(d, current_time, timeout_threshold) for d in docs]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"lookup 失败: {str(e)}")


@router.get("/agents/item/{agent_id}", response_model=AgentInfo)
async def get_agent_item(agent_id: str):
    """单条 Agent（详情页刷新、分页列表外跳转）。"""
    try:
        agents_collection = db.get_collection("agents")
        doc = await agents_collection.find_one({"agent_id": agent_id})
        if not doc:
            raise HTTPException(status_code=404, detail="Agent 不存在")
        current_time = datetime.now().timestamp()
        timeout_threshold = settings.AGENT_HEARTBEAT_TIMEOUT
        return _doc_to_agent_info(doc, current_time, timeout_threshold)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取 Agent 失败: {str(e)}")


@router.post("/agents/item/{agent_id}/browser-tabs/start")
async def start_agent_browser_tabs_task(
    agent_id: str,
    request: Request,
    username: str = Depends(require_console_user),
):
    """
    仅将 get_tabs 任务写入队列并立即返回 task_id。
    Agent 在下次心跳拉任务执行；控制台用 GET .../poll 短轮询取结果，避免单次 HTTP 长时间阻塞。
    """
    try:
        tasks_collection = db.get_collection("tasks")
        task_id = str(uuid.uuid4())
        plan_body = build_plan_payload(TaskAction.GET_TABS, {})
        task_doc = TaskDocument(
            task_id=task_id,
            agent_id=agent_id,
            action=DomainTaskAction.PLAN,
            payload=plan_body,
            status=DomainTaskStatus.PENDING,
        )
        await tasks_collection.insert_one(task_doc.to_dict())
        await audit_operation(
            username=username,
            request=request,
            action="浏览器标签任务",
            summary=f"{username} 向 Agent {agent_id} 下发「获取标签页」任务（异步，task_id={task_id}）",
            detail={"agent_id": agent_id, "task_id": task_id, "mode": "async_poll"},
        )
        return {"task_id": task_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/agents/item/{agent_id}/browser-tabs/poll")
async def poll_agent_browser_tabs_task(
    agent_id: str,
    task_id: str = Query(..., description="POST .../browser-tabs/start 返回的 task_id"),
):
    """单次查询 vault 是否已有标签页结果，立即返回（不阻塞等待 Agent）。"""
    try:
        tasks_collection = db.get_collection("tasks")
        vault_collection = db.get_collection("vault")
        task = await tasks_collection.find_one({"task_id": task_id, "agent_id": agent_id})
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在或不属于该 Agent")
        if task.get("status") == "failed":
            return {"pending": False, "ok": False, "tabs": [], "error": "timeout"}
        vault_doc = await vault_collection.find_one({"task_id": task_id, "data_type": "completed"})
        tabs_data = _tabs_list_from_vault_doc(vault_doc)
        if tabs_data is not None:
            await tasks_collection.update_one(
                {"task_id": task_id},
                {"$set": {"status": "completed"}},
            )
            return {"pending": False, "ok": True, "tabs": tabs_data, "error": None}
        if vault_doc:
            return {"pending": False, "ok": False, "tabs": [], "error": "invalid_payload"}
        return {"pending": True, "ok": False, "tabs": [], "error": None}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/agents/item/{agent_id}/browser-tabs")
async def get_agent_browser_tabs(
    agent_id: str,
    request: Request,
    username: str = Depends(require_console_user),
):
    """
    同步等待标签页结果（最长约 15s）。控制台已改用 POST start + GET poll；此接口保留给脚本或旧客户端。
    """
    import asyncio

    try:
        tasks_collection = db.get_collection("tasks")
        vault_collection = db.get_collection("vault")

        task_id = str(uuid.uuid4())
        plan_body = build_plan_payload(TaskAction.GET_TABS, {})
        task_doc = TaskDocument(
            task_id=task_id,
            agent_id=agent_id,
            action=DomainTaskAction.PLAN,
            payload=plan_body,
            status=DomainTaskStatus.PENDING,
        )
        await tasks_collection.insert_one(task_doc.to_dict())

        for _ in range(30):
            await asyncio.sleep(0.5)
            vault_doc = await vault_collection.find_one({"task_id": task_id, "data_type": "completed"})
            tabs_data = _tabs_list_from_vault_doc(vault_doc)
            if tabs_data is not None:
                await tasks_collection.update_one(
                    {"task_id": task_id},
                    {"$set": {"status": "completed"}},
                )
                await audit_operation(
                    username=username,
                    request=request,
                    action="浏览器标签任务",
                    summary=f"{username} 同步拉取 Agent {agent_id} 标签页成功（task_id={task_id}）",
                    detail={
                        "agent_id": agent_id,
                        "task_id": task_id,
                        "mode": "sync_wait",
                        "tab_count": len(tabs_data) if isinstance(tabs_data, list) else None,
                    },
                )
                return {"ok": True, "tabs": tabs_data, "error": None}

        await tasks_collection.update_one(
            {"task_id": task_id},
            {"$set": {"status": "failed"}},
        )
        await audit_operation(
            username=username,
            request=request,
            action="浏览器标签任务",
            summary=f"{username} 同步拉取 Agent {agent_id} 标签页超时（task_id={task_id}）",
            detail={"agent_id": agent_id, "task_id": task_id, "mode": "sync_wait", "result": "timeout"},
        )
        return {"ok": False, "tabs": [], "error": "timeout"}
    except Exception as e:
        return {"ok": False, "tabs": [], "error": str(e)}


@router.patch("/agents/item/{agent_id}/beacon", response_model=AgentInfo)
async def patch_agent_beacon(agent_id: str, body: AgentBeaconPatch):
    """
    设置 Beacon 间隔与抖动百分比（与 Cobalt Strike sleep / jitter% 类似）。
    抖动半幅 ms = round(base_ms * jitter_pct / 100)，由下次心跳响应 beacon 下发给扩展。
    """
    try:
        jitter_ms = int(round(body.hb_base_ms * body.hb_jitter_pct / 100.0))
        if jitter_ms < 0:
            jitter_ms = 0
        max_j = max(0, body.hb_base_ms - 1500)
        if jitter_ms > max_j:
            jitter_ms = max_j
        agents_collection = db.get_collection("agents")
        res = await agents_collection.update_one(
            {"agent_id": agent_id},
            {"$set": {"hb_base_ms": body.hb_base_ms, "hb_jitter_ms": jitter_ms}},
        )
        if res.matched_count == 0:
            raise HTTPException(status_code=404, detail="Agent 不存在")
        doc = await agents_collection.find_one({"agent_id": agent_id})
        current_time = datetime.now().timestamp()
        timeout_threshold = settings.AGENT_HEARTBEAT_TIMEOUT
        return _doc_to_agent_info(doc, current_time, timeout_threshold)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/agents/item/{agent_id}/remark", response_model=AgentInfo)
async def patch_agent_remark(agent_id: str, body: AgentRemarkPatch):
    """更新控制端可见备注（不含敏感逻辑）。"""
    try:
        agents_collection = db.get_collection("agents")
        res = await agents_collection.update_one(
            {"agent_id": agent_id},
            {"$set": {"remark": body.remark}},
        )
        if res.matched_count == 0:
            raise HTTPException(status_code=404, detail="Agent 不存在")
        doc = await agents_collection.find_one({"agent_id": agent_id})
        current_time = datetime.now().timestamp()
        timeout_threshold = settings.AGENT_HEARTBEAT_TIMEOUT
        return _doc_to_agent_info(doc, current_time, timeout_threshold)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/agents", response_model=AgentListPage)
async def get_agents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    online_only: bool = Query(False),
    offline_only: bool = Query(False, description="仅查询离线"),
    blocklist_only: bool = Query(False, description="仅查询黑名单"),
    q: str = Query("", max_length=96, description="按 agent_id / remark / public_ip 模糊搜索"),
    sort: str = Query("last_seen"),
    order: str = Query("desc"),
):
    """
    分页获取 Agent 列表（大规模部署请调大 page_size 或配合 online_only）。
    在线判断：last_seen 距现在小于 AGENT_HEARTBEAT_TIMEOUT 秒。
    blocklist_only=True 时从黑名单查询（可能不在 agents 集合中）。
    """
    try:
        current_time = datetime.now().timestamp()
        timeout_threshold = settings.AGENT_HEARTBEAT_TIMEOUT
        sort_field = sort if sort in _SORT_FIELDS else "last_seen"
        sort_dir = -1 if order.lower() != "asc" else 1

        kw = q.strip()

        if blocklist_only:
            blocks_collection = db.get_collection("agent_blocks")
            agents_collection = db.get_collection("agents")

            block_query: dict = {}
            if kw:
                block_query = {"agent_id": {"$regex": re.escape(kw), "$options": "i"}}

            total = await blocks_collection.count_documents(block_query)
            skip = (page - 1) * page_size
            block_docs = await (
                blocks_collection.find(block_query)
                .sort("created_at", sort_dir)
                .skip(skip)
                .limit(page_size)
                .to_list(length=page_size)
            )

            items = []
            for block_doc in block_docs:
                agent_id = block_doc.get("agent_id", "")
                agent_doc = await agents_collection.find_one({"agent_id": agent_id})
                if agent_doc:
                    items.append(_doc_to_agent_info(agent_doc, current_time, timeout_threshold))
                else:
                    items.append(
                        AgentInfo(
                            id=None,
                            agent_id=agent_id,
                            ip="",
                            user_agent="",
                            os="",
                            last_seen=0.0,
                            created_at=block_doc.get("created_at"),
                            is_online=False,
                            browser=None,
                            language=None,
                            timezone=None,
                            timezone_offset_minutes=None,
                            hb_base_ms=None,
                            hb_jitter_ms=None,
                            geo_country=None,
                            geo_country_name=None,
                            geo_region=None,
                            geo_city=None,
                            public_ip=None,
                            local_ips=[],
                            screen_resolution=None,
                            platform=None,
                            seq=None,
                            remark=None,
                        )
                    )

            return AgentListPage(
                items=items,
                total=total,
                page=page,
                page_size=page_size,
            )

        agents_collection = db.get_collection("agents")
        query: dict = {}
        if online_only:
            query["last_seen"] = {"$gte": current_time - timeout_threshold}
        elif offline_only:
            query["last_seen"] = {"$lt": current_time - timeout_threshold}
        if kw:
            query["$or"] = [
                {"agent_id": {"$regex": re.escape(kw), "$options": "i"}},
                {"remark": {"$regex": re.escape(kw), "$options": "i"}},
                {"public_ip": {"$regex": re.escape(kw), "$options": "i"}},
            ]

        total = await agents_collection.count_documents(query)
        skip = (page - 1) * page_size
        cursor = (
            agents_collection.find(query)
            .sort(sort_field, sort_dir)
            .skip(skip)
            .limit(page_size)
        )
        docs = await cursor.to_list(length=page_size)
        items = [_doc_to_agent_info(d, current_time, timeout_threshold) for d in docs]

        return AgentListPage(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取 Agent 列表失败: {str(e)}")
