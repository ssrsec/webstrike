"""
控制台站点策略（登录路径可见性、根路径重定向等），需已登录。
"""
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from core.database import db
from services.console_bootstrap import validate_login_path, validate_decoy_template
from services.decoy_page_templates import decoy_template_doc_exists, normalize_decoy_template_for_api
from services.noise_config import get_noise_rules, update_noise_rules
from services.routing_config import get_routing_rules, update_routing_rules
from deps.auth import require_console_user
from services.audit_log import audit_operation
from routers.console_decoy_templates import router as console_decoy_templates_router

router = APIRouter(prefix="/console", tags=["Console Site"])
router.include_router(console_decoy_templates_router)


class SiteSettingsResponse(BaseModel):
    login_path_hidden: bool
    anonymous_root_redirect_url: Optional[str] = None
    login_path: str = "/login"
    decoy_template: str = "nginx"


class SiteSettingsPatch(BaseModel):
    login_path_hidden: Optional[bool] = None
    anonymous_root_redirect_url: Optional[str] = Field(None, max_length=2048)
    login_path: Optional[str] = Field(None, max_length=80)
    decoy_template: Optional[str] = Field(None, max_length=32)


@router.get("/site-settings", response_model=SiteSettingsResponse)
async def get_site_settings():
    coll = db.get_collection("console_site_settings")
    doc = await coll.find_one({"_id": "default"})
    if not doc:
        return SiteSettingsResponse(
            login_path_hidden=False,
            anonymous_root_redirect_url=None,
            login_path="/login",
            decoy_template="nginx",
        )
    redirect = doc.get("anonymous_root_redirect_url")
    if isinstance(redirect, str):
        redirect = redirect.strip() or None
    lp = doc.get("login_path") or "/login"
    stored_key = str(doc.get("decoy_template") or "nginx").strip().lower() or "nginx"
    eff = await normalize_decoy_template_for_api(str(doc.get("decoy_template") or "nginx"))
    if eff != stored_key:
        now_ts = datetime.now(timezone.utc).timestamp()
        await coll.update_one(
            {"_id": "default"},
            {"$set": {"decoy_template": eff, "updated_at": now_ts}},
        )
    return SiteSettingsResponse(
        login_path_hidden=bool(doc.get("login_path_hidden", False)),
        anonymous_root_redirect_url=redirect,
        login_path=lp if isinstance(lp, str) else "/login",
        decoy_template=eff,
    )


@router.patch("/site-settings", response_model=SiteSettingsResponse)
async def patch_site_settings(
    body: SiteSettingsPatch,
    request: Request,
    username: str = Depends(require_console_user),
):
    coll = db.get_collection("console_site_settings")
    doc = await coll.find_one({"_id": "default"})
    if not doc:
        raise HTTPException(status_code=500, detail="站点配置未初始化")

    update: dict = {}
    if body.login_path_hidden is not None:
        update["login_path_hidden"] = body.login_path_hidden
    if body.anonymous_root_redirect_url is not None:
        v = body.anonymous_root_redirect_url.strip()
        update["anonymous_root_redirect_url"] = v or None
    if body.login_path is not None:
        lp = body.login_path.strip()
        if not validate_login_path(lp):
            raise HTTPException(
                status_code=400,
                detail="login_path 须为以 / 开头的路径，仅含字母数字、/_-，长度 1–80",
            )
        update["login_path"] = lp
    if body.decoy_template is not None:
        dt = body.decoy_template.strip().lower()
        if not validate_decoy_template(dt):
            raise HTTPException(
                status_code=400,
                detail="decoy_template 须为 nginx 或有效的自定义模板 ID（Mongo ObjectId）",
            )
        if dt != "nginx" and not await decoy_template_doc_exists(dt):
            raise HTTPException(
                status_code=400,
                detail="所选自定义伪装模板不存在或已删除",
            )
        update["decoy_template"] = dt

    if not update:
        return await get_site_settings()

    update["updated_at"] = datetime.now(timezone.utc).timestamp()
    await coll.update_one({"_id": "default"}, {"$set": update})
    await audit_operation(
        username=username,
        request=request,
        action="修改站点配置",
        summary=f"{username} 修改控制台站点策略（{', '.join(update.keys())}）",
        detail={"updated_fields": list(update.keys()), "values": {k: v for k, v in update.items() if k != "updated_at"}},
        category="operation",
    )
    return await get_site_settings()


@router.get("/noise-config")
async def get_noise_config_api():
    rules = await get_noise_rules()
    return {"rules": rules}


@router.put("/noise-config")
async def put_noise_config_api(
    request: Request,
    username: str = Depends(require_console_user),
):
    body = await request.json()
    rules = body.get("rules")
    if not isinstance(rules, dict):
        raise HTTPException(status_code=400, detail="rules 须为 JSON 对象")
    updated = await update_noise_rules(rules)
    await audit_operation(
        username=username,
        request=request,
        action="更新噪声过滤规则",
        summary=f"{username} 更新 Agent 噪声过滤规则",
        category="operation",
    )
    return {"rules": updated}


@router.get("/routing-config")
async def get_routing_config_api():
    rules = await get_routing_rules()
    return {"rules": rules}


@router.put("/routing-config")
async def put_routing_config_api(
    request: Request,
    username: str = Depends(require_console_user),
):
    body = await request.json()
    rules = body.get("rules")
    if not isinstance(rules, dict):
        raise HTTPException(status_code=400, detail="rules 须为 JSON 对象")
    updated = await update_routing_rules(rules)
    await audit_operation(
        username=username,
        request=request,
        action="更新直出路由规则",
        summary=f"{username} 更新 MITM 直出路由规则",
        category="operation",
    )
    return {"rules": updated}
