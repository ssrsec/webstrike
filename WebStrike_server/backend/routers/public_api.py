from typing import Any, Dict, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from core.config import settings
from core.database import db
from models.schemas import TaskOpcodesPublic
from services.agent_lexicon import LEXICON
from services.agent_transport_crypto import is_agent_transport_enc_enabled
from services.client_ip import get_client_ip
from services.decoy_page_templates import normalize_decoy_template_for_api, resolve_decoy_html
from services.login_transport_aes import create_login_crypto_session
from services.task_plan import OPCODE_LABELS

router = APIRouter(prefix="/public", tags=["Public"])


def _external_origin_for_request(request: Request) -> str:
    origin = str(request.headers.get("origin") or "").strip()
    if origin:
        try:
            p = urlparse(origin)
            if p.scheme in {"http", "https"} and p.netloc:
                return f"{p.scheme}://{p.netloc}"
        except Exception:
            pass
    xf_proto = str(request.headers.get("x-forwarded-proto") or "").strip().lower()
    xf_host = str(request.headers.get("x-forwarded-host") or "").strip()
    xf_port = str(request.headers.get("x-forwarded-port") or "").strip()
    if xf_host:
        host = xf_host.split(",")[0].strip()
        if host:
            if ":" not in host and xf_port and xf_port.isdigit():
                if not ((xf_proto == "http" and xf_port == "80") or (xf_proto == "https" and xf_port == "443")):
                    host = f"{host}:{xf_port}"
            scheme = xf_proto if xf_proto in {"http", "https"} else request.url.scheme
            return f"{scheme}://{host}"
    host = str(request.headers.get("host") or "").strip()
    if host:
        scheme = xf_proto if xf_proto in {"http", "https"} else request.url.scheme
        return f"{scheme}://{host}"
    return str(request.base_url).rstrip("/")


@router.get("/root-entry")
async def public_root_entry(request: Request):
    coll = db.get_collection("console_site_settings")
    doc = await coll.find_one({"_id": "default"}) or {}
    hidden = bool(doc.get("login_path_hidden", False))
    login_path = str(doc.get("login_path") or "/login")
    if not login_path.startswith("/"):
        login_path = "/login"
    anon_redirect = doc.get("anonymous_root_redirect_url")
    anon_redirect = anon_redirect.strip() if isinstance(anon_redirect, str) else None
    if not anon_redirect:
        anon_redirect = None
    decoy_key = str(doc.get("decoy_template") or "nginx").strip().lower() or "nginx"
    decoy_html = await resolve_decoy_html(decoy_key)
    no_cache = {"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0", "Pragma": "no-cache", "Expires": "0"}
    if hidden:
        if anon_redirect:
            return RedirectResponse(url=anon_redirect, status_code=302, headers=no_cache)
        return HTMLResponse(content=decoy_html, status_code=200, headers=no_cache)
    return RedirectResponse(url=login_path, status_code=302, headers=no_cache)


@router.get("/login-crypto")
async def get_login_crypto_params():
    return create_login_crypto_session()


@router.get("/site-config")
async def get_site_config():
    coll = db.get_collection("console_site_settings")
    doc = await coll.find_one({"_id": "default"})
    if not doc:
        return {"login_path_hidden": False, "anonymous_root_redirect_url": None, "login_path": "/login", "decoy_template": "nginx"}
    redirect: Optional[str] = doc.get("anonymous_root_redirect_url")
    if redirect is not None and isinstance(redirect, str):
        redirect = redirect.strip() or None
    lp = doc.get("login_path") or "/login"
    if not isinstance(lp, str) or not lp.startswith("/"):
        lp = "/login"
    dt = await normalize_decoy_template_for_api(str(doc.get("decoy_template") or "nginx"))
    return {"login_path_hidden": bool(doc.get("login_path_hidden", False)), "anonymous_root_redirect_url": redirect, "login_path": lp, "decoy_template": dt}


@router.get("/client-ip")
async def public_client_ip(request: Request) -> Dict[str, str]:
    return {"ip": get_client_ip(request)}


@router.get("/lexicon", response_model=Dict[str, str])
async def get_agent_lexicon() -> Dict[str, str]:
    return dict(LEXICON)


@router.get("/task-opcodes", response_model=TaskOpcodesPublic)
async def get_task_opcodes() -> TaskOpcodesPublic:
    return TaskOpcodesPublic(opcodes=dict(OPCODE_LABELS))


@router.get("/ch-cfg")
async def get_channel_config(request: Request) -> Dict[str, Any]:
    base = _external_origin_for_request(request)
    api = settings.API_V1_PREFIX.rstrip("/")
    ag = settings.AGENT_HTTP_PREFIX.strip("/")
    return {
        "httpOrigin": base,
        "apiPrefix": api,
        "agentHttpPrefix": ag,
        "agentHttpBase": f"{base}{api}/{ag}",
        "endpoints": {
            "register": settings.AGENT_EP_REGISTER.strip("/"),
            "pulse": settings.AGENT_EP_HEARTBEAT.strip("/"),
            "ingest": settings.AGENT_EP_EXFIL.strip("/"),
        },
        "wsAgentPath": settings.AGENT_WS_AGENT_SUFFIX,
        "wsAgentUrlPath": f"{settings.API_V1_PREFIX.rstrip('/')}{settings.AGENT_WS_AGENT_SUFFIX}",
        "wsOperatorPath": settings.AGENT_WS_OPERATOR_SUFFIX,
        "agentTransportEnc": is_agent_transport_enc_enabled(),
        "agent_public_port": int(settings.WEBSTRIKE_AGENT_PORT),
    }
