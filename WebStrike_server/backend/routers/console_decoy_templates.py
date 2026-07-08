"""
控制台：自定义根路径伪装 HTML 模板（MongoDB）。
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from core.database import db
from deps.auth import require_console_user
from services.audit_log import audit_operation
from services.decoy_page_templates import (
    MAX_DECOY_NAME_LEN,
    decoy_template_doc_exists,
    decoy_template_to_summary,
    validate_decoy_html_document,
)

# 须为 /decoy-templates：父路由 console_site 已有 prefix=/console，勿再写 /console/… 以免变成 /console/console/decoy-templates
router = APIRouter(prefix="/decoy-templates", tags=["Decoy Page Templates"])


class DecoyTemplateCreateBody(BaseModel):
    name: str = Field(..., min_length=1, max_length=MAX_DECOY_NAME_LEN)
    html: str = Field(..., min_length=1)


class DecoyTemplatePatchBody(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=MAX_DECOY_NAME_LEN)
    html: Optional[str] = Field(None, min_length=1)


async def _active_decoy_template_id() -> str:
    site = db.get_collection("console_site_settings")
    sdoc = await site.find_one({"_id": "default"})
    dt = str((sdoc or {}).get("decoy_template") or "nginx").strip().lower()
    if dt == "nginx":
        return ""
    return dt


@router.get("", include_in_schema=True)
async def list_decoy_templates(
    page: int = Query(1, ge=1),
    page_size: int = Query(8, ge=1, le=50),
    for_select: bool = Query(False, description="为 true 时不分页，最多 500 条，供下拉框使用"),
    _username: str = Depends(require_console_user),
) -> Dict[str, Any]:
    coll = db.get_collection("decoy_page_templates")
    active = await _active_decoy_template_id()
    if for_select:
        cur = coll.find({}).sort("name", 1).limit(500)
        items: List[Dict[str, Any]] = []
        async for doc in cur:
            oid = doc.get("_id")
            items.append(
                {
                    "id": str(oid) if oid is not None else "",
                    "name": str(doc.get("name") or "").strip() or str(oid),
                }
            )
        return {
            "ok": True,
            "items": items,
            "total": len(items),
            "page": 1,
            "page_size": len(items),
            "active_decoy_template_id": active,
        }
    total = await coll.count_documents({})
    skip = (page - 1) * page_size
    cur = coll.find({}).sort("updated_at", -1).skip(skip).limit(page_size)
    items = []
    async for doc in cur:
        items.append(decoy_template_to_summary(doc))
    return {
        "ok": True,
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "active_decoy_template_id": active,
    }


@router.get("/{template_id}")
async def get_decoy_template(
    template_id: str,
    _username: str = Depends(require_console_user),
) -> Dict[str, Any]:
    try:
        oid = ObjectId(template_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="无效的模板 ID")
    coll = db.get_collection("decoy_page_templates")
    doc = await coll.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=404, detail="模板不存在")
    return {
        "ok": True,
        **decoy_template_to_summary(doc),
        "html": str(doc.get("html") or ""),
    }


@router.post("")
async def create_decoy_template(
    body: DecoyTemplateCreateBody,
    request: Request,
    username: str = Depends(require_console_user),
) -> Dict[str, Any]:
    ok, msg = validate_decoy_html_document(body.html)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    now_ts = datetime.now(timezone.utc).timestamp()
    coll = db.get_collection("decoy_page_templates")
    doc = {
        "name": body.name.strip()[:MAX_DECOY_NAME_LEN],
        "html": body.html.strip(),
        "updated_at": now_ts,
        "updated_by": username,
        "created_at": now_ts,
        "created_by": username,
    }
    ins = await coll.insert_one(doc)
    tid = str(ins.inserted_id)
    saved = await coll.find_one({"_id": ins.inserted_id})
    await audit_operation(
        username=username,
        request=request,
        action="创建伪装模板",
        summary=f"{username} 创建根路径伪装模板 {tid}",
        detail={"template_id": tid, "name": doc["name"]},
        category="operation",
    )
    return {"ok": True, "id": tid, **decoy_template_to_summary(saved or {})}


@router.patch("/{template_id}")
async def patch_decoy_template(
    template_id: str,
    body: DecoyTemplatePatchBody,
    request: Request,
    username: str = Depends(require_console_user),
) -> Dict[str, Any]:
    try:
        oid = ObjectId(template_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="无效的模板 ID")
    if body.name is None and body.html is None:
        raise HTTPException(status_code=400, detail="无更新字段")
    if body.html is not None:
        ok, msg = validate_decoy_html_document(body.html)
        if not ok:
            raise HTTPException(status_code=400, detail=msg)
    coll = db.get_collection("decoy_page_templates")
    doc0 = await coll.find_one({"_id": oid})
    if not doc0:
        raise HTTPException(status_code=404, detail="模板不存在")
    update: Dict[str, Any] = {"updated_at": datetime.now(timezone.utc).timestamp(), "updated_by": username}
    if body.name is not None:
        update["name"] = body.name.strip()[:MAX_DECOY_NAME_LEN]
    if body.html is not None:
        update["html"] = body.html.strip()
    await coll.update_one({"_id": oid}, {"$set": update})
    doc = await coll.find_one({"_id": oid})
    await audit_operation(
        username=username,
        request=request,
        action="编辑伪装模板",
        summary=f"{username} 更新根路径伪装模板 {template_id}",
        detail={"template_id": template_id, "fields": list(update.keys())},
        category="operation",
    )
    return {"ok": True, **decoy_template_to_summary(doc or {}), "html": str((doc or {}).get("html") or "")}


@router.delete("/{template_id}")
async def delete_decoy_template(
    template_id: str,
    request: Request,
    username: str = Depends(require_console_user),
) -> Dict[str, Any]:
    try:
        oid = ObjectId(template_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="无效的模板 ID")
    site = db.get_collection("console_site_settings")
    sdoc = await site.find_one({"_id": "default"})
    sel = str((sdoc or {}).get("decoy_template") or "nginx").strip().lower()
    if sel == template_id.strip().lower():
        raise HTTPException(
            status_code=409,
            detail="该模板正被用作根路径伪装页，请先在系统设置中更换为其它模板后再删除",
        )
    coll = db.get_collection("decoy_page_templates")
    res = await coll.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="模板不存在")
    await audit_operation(
        username=username,
        request=request,
        action="删除伪装模板",
        summary=f"{username} 删除根路径伪装模板 {template_id}",
        detail={"template_id": template_id},
        category="operation",
    )
    return {"ok": True, "deleted": template_id}
