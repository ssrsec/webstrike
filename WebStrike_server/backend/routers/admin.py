"""
Admin API 路由 - 供 Vue 前端调用

实现已拆分为多个子模块，此处仅聚合为同一 APIRouter。
"""
from fastapi import APIRouter

from routers import admin_agents, admin_extension, admin_replay, admin_tasks_ops

router = APIRouter()

router.include_router(admin_extension.router)
router.include_router(admin_agents.router)
router.include_router(admin_tasks_ops.router)
router.include_router(admin_replay.router)
# admin_operator_mitm 在 main.py 单独挂载：WebSocket 仅用 URL ?token=，不能走全局 HTTPBearer
