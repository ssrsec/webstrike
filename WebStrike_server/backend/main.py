"""
WebStrike Backend - FastAPI 主入口
"""
import logging

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import HTMLResponse
from contextlib import asynccontextmanager
from core.database import db
from core.config import settings
from deps.auth import require_console_user
from routers import agent, admin, admin_operator_mitm, websocket, proxy, public_api, auth, console_site, templates, audit_logs
from services.proxy_node_manager import manager
from services.console_bootstrap import ensure_console_ready
from services.agent_transport_key_store import init_runtime_agent_transport_key
from services.jwt_key_store import init_runtime_jwt_key
from services.deploy_audit_bootstrap import ensure_deployment_audit_log
from services.geoip_bootstrap import require_geoip_mmdb
from services.noise_config import ensure_noise_config
from services.routing_config import ensure_routing_config


def _configure_root_logging() -> None:
    """让应用 logger 在 gunicorn/docker 下可见；级别由 WEBSTRIKE_LOG_LEVEL 控制。"""
    name = (settings.WEBSTRIKE_LOG_LEVEL or "INFO").strip().upper()
    level = getattr(logging, name, logging.INFO)
    fmt = "%(asctime)s | %(levelname)-5s | %(name)s | %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(level=level, format=fmt, datefmt=datefmt)
    else:
        root.setLevel(level)
        for h in root.handlers:
            h.setLevel(level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    _configure_root_logging()
    require_geoip_mmdb()
    await db.connect()
    await init_runtime_agent_transport_key()
    await init_runtime_jwt_key()
    await ensure_console_ready()
    await ensure_deployment_audit_log()
    await ensure_noise_config()
    await ensure_routing_config()
    await manager.reload()
    try:
        yield
    finally:
        await manager.stop_all()
        await db.disconnect()


app = FastAPI(
    title="WebStrike Backend",
    description="WebStrike C2 服务器",
    version="1.0.0",
    lifespan=lifespan,
)

# 配置 CORS（局域网用 IP 打开前端时，须匹配 CORS_ALLOW_ORIGIN_REGEX 或写入 CORS_ORIGINS）
_cors_kw: dict = {
    "allow_origins": list(settings.CORS_ORIGINS),
    "allow_credentials": True,
    "allow_methods": ["*"],
    "allow_headers": ["*"],
}
if getattr(settings, "CORS_ALLOW_ORIGIN_REGEX", None):
    _cors_kw["allow_origin_regex"] = settings.CORS_ALLOW_ORIGIN_REGEX
app.add_middleware(CORSMiddleware, **_cors_kw)

# 注册路由（Agent 通道无控制台 JWT；Admin/Proxy/站点策略需登录）
app.include_router(public_api.router, prefix=settings.API_V1_PREFIX)
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)

_agent_prefix = f"{settings.API_V1_PREFIX.rstrip('/')}/{settings.AGENT_HTTP_PREFIX.strip('/')}"
app.include_router(agent.router, prefix=_agent_prefix, tags=["Agent"])
app.include_router(
    admin.router,
    prefix=f"{settings.API_V1_PREFIX}/admin",
    tags=["Admin"],
    dependencies=[Depends(require_console_user)],
)
# MITM：WS 升级请求无法带标准 Bearer 头，鉴权在 handler 内用 query token；故不得挂在 admin 全局 Depends 上
app.include_router(
    admin_operator_mitm.router,
    prefix=f"{settings.API_V1_PREFIX}/admin",
    tags=["Admin Operator MITM"],
)
app.include_router(
    proxy.router,
    prefix=f"{settings.API_V1_PREFIX}/admin",
    tags=["Proxy"],
    dependencies=[Depends(require_console_user)],
)
app.include_router(
    console_site.router,
    prefix=f"{settings.API_V1_PREFIX}/admin",
    tags=["Console Site"],
    dependencies=[Depends(require_console_user)],
)
app.include_router(
    templates.router,
    prefix=f"{settings.API_V1_PREFIX}/admin",
    tags=["Extension Templates"],
    dependencies=[Depends(require_console_user)],
)
app.include_router(
    audit_logs.router,
    prefix=f"{settings.API_V1_PREFIX}/admin",
    tags=["Audit Logs"],
    dependencies=[Depends(require_console_user)],
)
app.include_router(websocket.router, prefix=settings.API_V1_PREFIX, tags=["WebSocket"])

# 部分 IdP 会把 redirect_uri 配在控制台同源的 /api/ 下；落到此页时跳回 API 前缀并保留 query/hash。
_MSAL_API_BOUNCE_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"/><title>…</title></head><body>
<script>
(function () {
  var q = window.location.search || "";
  var h = window.location.hash || "";
  window.location.replace((window.location.origin || "") + "__WS_API_V1__" + q + h);
})();
</script></body></html>"""


@app.get("/api")
@app.get("/api/")
async def msal_api_redirect_bounce():
    ap = settings.API_V1_PREFIX.rstrip("/")
    html = _MSAL_API_BOUNCE_HTML.replace("__WS_API_V1__", ap)
    return HTMLResponse(content=html, status_code=200)


@app.get("/")
async def root():
    """根路径"""
    return {"message": "WebStrike Backend API", "version": "1.0.0"}


@app.get("/health")
async def health():
    """健康检查"""
    return {"status": "healthy"}


if __name__ == "__main__":
    # 本地明文调试：uvicorn 直连。生产镜像请用 gunicorn + deploy/gunicorn.conf.py（见 docker-entrypoint-server.sh）
    import os

    import uvicorn

    _host = (os.environ.get("HOST") or "0.0.0.0").strip() or "0.0.0.0"
    _port = int(
        os.environ.get("PORT")
        or os.environ.get("WEBSTRIKE_AGENT_PORT")
        or "8000",
    )
    uvicorn.run(app, host=_host, port=_port)
