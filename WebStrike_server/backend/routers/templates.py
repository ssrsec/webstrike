"""
扩展模板管理 API
"""
import base64
import json
import re
import zipfile
import io
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, Form, Query
from datetime import datetime
from typing import Optional, Tuple, List
from bson import ObjectId

from core.database import db
from deps.auth import require_console_user
from services.audit_log import audit_operation

router = APIRouter()


def _join_zip_path(manifest_dir: str, rel: str) -> str:
    rel = rel.replace("\\", "/").lstrip("/")
    if not manifest_dir:
        return rel
    base = manifest_dir.rstrip("/")
    return f"{base}/{rel}" if base else rel


def _normalize_icon_rel(rel: str) -> str:
    """
    扩展内相对路径规范化：反斜杠、去首尾空白、去掉前导 ./（可重复）。
    不使用 lstrip('./')，避免把「..」开头的恶意路径误削成合法片段。
    """
    s = str(rel).strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.lstrip("/")


def _manifest_version_is_v3(manifest: dict) -> bool:
    """兼容 manifest_version 为数字 3、字符串 \"3\"、或 3.0 等常见写法。"""
    v = manifest.get("manifest_version")
    if v is None:
        return False
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, float)):
        try:
            return int(v) == 3
        except (ValueError, OverflowError):
            return False
    if isinstance(v, str):
        t = v.strip()
        if t == "3":
            return True
        try:
            return int(float(t)) == 3
        except (ValueError, OverflowError):
            return False
    return False


def _sniff_image_mime(data: bytes) -> str:
    if not data or len(data) < 12:
        return "image/png"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    head = data[:256].lstrip()
    if head.startswith(b"<") and b"svg" in head[:120].lower():
        return "image/svg+xml"
    return "image/png"


def _zip_lower_index(z: zipfile.ZipFile) -> dict:
    """ZIP 内路径 → 实际成员名（不区分大小写，后者覆盖前者）"""
    m: dict = {}
    for name in z.namelist():
        if name.endswith("/"):
            continue
        m[name.replace("\\", "/").lower()] = name.replace("\\", "/")
    return m


def _resolve_zip_member(z: zipfile.ZipFile, idx: dict, manifest_dir: str, rel: str) -> Optional[str]:
    rel_n = _normalize_icon_rel(rel)
    if not rel_n:
        return None
    candidates: List[str] = []
    if manifest_dir:
        candidates.append(_join_zip_path(manifest_dir, rel_n))
    candidates.append(rel_n)
    for c in candidates:
        key = c.replace("\\", "/").lower()
        if key in idx:
            return idx[key]
    return None


def _collect_icon_paths_from_manifest(manifest: dict) -> List[str]:
    """收集 manifest 中可能出现的图标路径（含任意尺寸、action.default_icon、嵌套 light/dark）"""
    paths: List[str] = []

    def walk_icon_val(o) -> None:
        if isinstance(o, str) and o.strip():
            paths.append(_normalize_icon_rel(o))
        elif isinstance(o, dict):
            for v in o.values():
                walk_icon_val(v)
        elif isinstance(o, list):
            for item in o:
                walk_icon_val(item)

    icons = manifest.get("icons")
    if icons is not None:
        walk_icon_val(icons)

    action = manifest.get("action")
    if isinstance(action, dict):
        walk_icon_val(action.get("default_icon"))

    seen = set()
    out: List[str] = []
    for p in paths:
        if p and p not in seen:
            seen.add(p)
            out.append(p)
    return out


def _icon_path_sort_key(p: str) -> tuple:
    base = p.rsplit("/", 1)[-1]
    m = re.search(r"(\d+)", base)
    n = int(m.group(1)) if m else 0
    return (-n, len(p), p)


def _read_best_icon_from_zip(
    z: zipfile.ZipFile, idx: dict, manifest_dir: str, manifest: dict
) -> Tuple[Optional[bytes], Optional[str]]:
    rels = _collect_icon_paths_from_manifest(manifest)
    rels.sort(key=_icon_path_sort_key)
    for rel in rels:
        member = _resolve_zip_member(z, idx, manifest_dir, rel)
        if not member:
            continue
        try:
            data = z.read(member)
            if data:
                return data, _sniff_image_mime(data)
        except (KeyError, OSError):
            continue
    return None, None


def _is_glob_pattern(s: str) -> bool:
    return any(c in s for c in "*?[")


def _safe_manifest_rel(p: str) -> str:
    """拒绝 manifest 中的路径穿越；返回规范相对路径。"""
    n = _normalize_icon_rel(p)
    if not n:
        return ""
    parts = n.split("/")
    if ".." in parts or parts[0] == "..":
        raise ValueError(f"manifest 含非法路径（不允许 ..）: {p}")
    return n


def _collect_manifest_linked_files(manifest: dict) -> List[str]:
    """
    收集 manifest 中必须存在于 ZIP 内的静态文件路径（不含通配符条目）。
    与生成器侧一致，避免上传未构建/缺文件的扩展导致「能生成 CRX 但无法加载」。

    注意：不校验 icons / action.default_icon 等图标路径——开源模板常只带部分尺寸或
    与声明不一致，Chrome 仍可加载；控制台缩略图由 _read_best_icon_from_zip 尽力提取。
    """
    out: List[str] = []

    def add_raw(p: object) -> None:
        if not isinstance(p, str) or not p.strip():
            return
        if _is_glob_pattern(p):
            return
        try:
            n = _safe_manifest_rel(p)
        except ValueError:
            raise
        if n:
            out.append(n)

    bg = manifest.get("background")
    if isinstance(bg, str):
        add_raw(bg)
    elif isinstance(bg, dict):
        add_raw(bg.get("service_worker"))

    add_raw(manifest.get("options_page"))
    oui = manifest.get("options_ui")
    if isinstance(oui, dict):
        add_raw(oui.get("page"))

    action = manifest.get("action") or manifest.get("browser_action")
    if isinstance(action, dict):
        add_raw(action.get("default_popup"))

    add_raw(manifest.get("devtools_page"))

    sandbox = manifest.get("sandbox")
    if isinstance(sandbox, dict):
        for pg in sandbox.get("pages") or []:
            add_raw(pg)

    sp = manifest.get("side_panel")
    if isinstance(sp, dict):
        add_raw(sp.get("default_path"))

    overrides = manifest.get("chrome_url_overrides")
    if isinstance(overrides, dict):
        for v in overrides.values():
            add_raw(v)

    for cs in manifest.get("content_scripts") or []:
        if not isinstance(cs, dict):
            continue
        for key in ("js", "css"):
            for item in cs.get(key) or []:
                add_raw(item)

    dnr = manifest.get("declarative_net_request")
    if isinstance(dnr, dict):
        for ruleset in dnr.get("rule_resources") or []:
            if isinstance(ruleset, dict):
                add_raw(ruleset.get("path"))

    for war in manifest.get("web_accessible_resources") or []:
        if not isinstance(war, dict):
            continue
        for res in war.get("resources") or []:
            add_raw(res)

    seen: set = set()
    deduped: List[str] = []
    for p in out:
        if p not in seen:
            seen.add(p)
            deduped.append(p)
    return deduped


def _validate_manifest_files_in_zip(
    z: zipfile.ZipFile, manifest_dir: str, manifest: dict
) -> None:
    idx = _zip_lower_index(z)
    missing: List[str] = []
    try:
        required = _collect_manifest_linked_files(manifest)
    except ValueError:
        raise
    for rel in required:
        if not _resolve_zip_member(z, idx, manifest_dir, rel):
            missing.append(rel)
    if missing:
        show = missing[:15]
        tail = len(missing) - len(show)
        msg = "ZIP 内缺少 manifest 引用的文件: " + ", ".join(show)
        if tail > 0:
            msg += f" … 等共 {len(missing)} 项"
        msg += "。请上传已通过「加载已解压的扩展」验证的完整目录（含构建产物，如 popup.html）。"
        raise ValueError(msg)


def _load_chrome_locale_messages(
    z: zipfile.ZipFile, idx: dict, manifest_dir: str, manifest: dict
) -> dict:
    """
    读取 _locales/<locale>/messages.json，用于把 manifest 里的 __MSG_xxx__ 解析成与浏览器一致的文案。
    优先 default_locale，其次 en / zh_CN / zh_TW。
    """
    order: List[str] = []
    dl = manifest.get("default_locale")
    if isinstance(dl, str) and dl.strip():
        order.append(dl.strip())
    for fb in ("en", "zh_CN", "zh_TW", "zh"):
        if fb not in order:
            order.append(fb)
    seen: set = set()
    for loc in order:
        if loc in seen:
            continue
        seen.add(loc)
        mem = _resolve_zip_member(z, idx, manifest_dir, f"_locales/{loc}/messages.json")
        if not mem:
            continue
        try:
            raw = z.read(mem).decode("utf-8-sig")
            data = json.loads(raw)
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            continue
    return {}


def _expand_i18n_placeholders(text: str, messages: dict, depth: int = 0) -> str:
    """解析 Chrome messages.json 内 $OTHER_KEY$ 嵌套引用（限深度，防循环）。"""
    if not messages or not text or depth > 12:
        return text

    def repl(m: re.Match) -> str:
        k = m.group(1)
        e = messages.get(k)
        if isinstance(e, dict) and isinstance(e.get("message"), str):
            return _expand_i18n_placeholders(e["message"], messages, depth + 1)
        return m.group(0)

    return re.sub(r"\$([A-Za-z0-9_@]+)\$", repl, text)


def _resolve_chrome_i18n_value(s: object, messages: dict) -> str:
    """将 __MSG_key__ 转为本地化字符串；无法解析时返回原字符串。"""
    if s is None:
        return ""
    if not isinstance(s, str):
        s = str(s)
    t = s.strip()
    if not t.startswith("__MSG_") or not t.endswith("__") or len(t) < 10:
        return s
    key = t[6:-2]
    entry = messages.get(key) if isinstance(messages, dict) else None
    if isinstance(entry, dict):
        msg = entry.get("message")
        if isinstance(msg, str) and msg:
            return _expand_i18n_placeholders(msg, messages)
    return s


def _find_manifest_paths_in_zip(z: zipfile.ZipFile) -> List[str]:
    paths: List[str] = []
    for name in z.namelist():
        if name.endswith("/"):
            continue
        p = name.replace("\\", "/")
        if p.startswith("__MACOSX/") or "/__MACOSX/" in p:
            continue
        if p.endswith("/.DS_Store") or p == ".DS_Store":
            continue
        base = p.rsplit("/", 1)[-1].lower()
        if base == "manifest.json":
            paths.append(p)
    return paths


def _extract_manifest_from_zip(
    zip_bytes: bytes,
) -> tuple[dict, Optional[str], Optional[bytes], Optional[str], dict]:
    """从 ZIP 提取 manifest、service_worker 路径、图标字节、图标 MIME、本地化表（解析 __MSG_*）"""
    try:
        with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as z:
            manifest_entries = _find_manifest_paths_in_zip(z)
            if not manifest_entries:
                raise ValueError("ZIP 内缺少 manifest.json")
            if len(manifest_entries) > 1:
                raise ValueError("ZIP 内存在多个 manifest.json，请只打包一个扩展目录后重试")

            manifest_path = manifest_entries[0]
            # utf-8-sig：去掉部分编辑器写入的 UTF-8 BOM，否则 json.loads 会报「Unexpected UTF-8 BOM」
            manifest_str = z.read(manifest_path).decode("utf-8-sig")
            manifest = json.loads(manifest_str)

            if not _manifest_version_is_v3(manifest):
                raise ValueError("仅支持 Manifest V3 扩展（manifest_version 须为 3）")

            sw_path = None
            bg = manifest.get("background")
            if isinstance(bg, str):
                sw_path = bg
            elif isinstance(bg, dict):
                sw_path = bg.get("service_worker")

            if not sw_path:
                raise ValueError("manifest 中未找到 background.service_worker")

            manifest_dir = manifest_path.rsplit("/", 1)[0] if "/" in manifest_path else ""
            idx = _zip_lower_index(z)
            sw_member = _resolve_zip_member(z, idx, manifest_dir, _normalize_icon_rel(sw_path))
            if not sw_member:
                raise ValueError(
                    f"找不到 background Service Worker 文件: {sw_path}（相对扩展根目录）"
                )
            _validate_manifest_files_in_zip(z, manifest_dir, manifest)

            icon_bytes, icon_mime = _read_best_icon_from_zip(z, idx, manifest_dir, manifest)

            locale_messages = _load_chrome_locale_messages(z, idx, manifest_dir, manifest)
            return manifest, sw_path, icon_bytes, icon_mime, locale_messages
    except zipfile.BadZipFile:
        raise ValueError("无效的 ZIP 文件")
    except json.JSONDecodeError:
        raise ValueError("manifest.json 格式错误")
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"解析 ZIP 失败: {str(e)}")


@router.post("/extension-templates")
async def create_template(
    request: Request,
    file: UploadFile = File(..., description="扩展 ZIP 文件"),
    name: Optional[str] = Form(None, description="模板名称（覆盖 manifest.name）"),
    description: Optional[str] = Form(None, description="模板描述（覆盖 manifest.description）"),
    username: str = Depends(require_console_user),
):
    """上传扩展 ZIP 作为模板，自动读取 manifest 信息"""
    try:
        zip_bytes = await file.read()
        if len(zip_bytes) > 50 * 1024 * 1024:  # 50MB
            raise HTTPException(status_code=400, detail="ZIP 文件过大（最大 50MB）")
        
        manifest, sw_path, icon_bytes, icon_mime, locale_messages = _extract_manifest_from_zip(
            zip_bytes
        )

        icon_b64 = None
        if icon_bytes:
            icon_b64 = base64.b64encode(icon_bytes).decode("ascii")

        # 名称/描述：表单优先；否则解析 __MSG_xxx__（与 Chrome 一致），避免控制台只显示占位符
        if name is not None and str(name).strip():
            template_name = str(name).strip()
        else:
            template_name = _resolve_chrome_i18n_value(
                manifest.get("name", "未命名扩展"), locale_messages
            )
            if not template_name or str(template_name).startswith("__MSG_"):
                template_name = "未命名扩展"

        if description is not None and str(description).strip():
            template_desc = str(description).strip()
        else:
            template_desc = _resolve_chrome_i18n_value(
                manifest.get("description", ""), locale_messages
            )
        
        # 存储到 MongoDB
        templates_collection = db.get_collection("extension_templates")
        template_id = str(ObjectId())
        now = datetime.now().timestamp()
        
        template_doc = {
            "template_id": template_id,
            "name": template_name,
            "description": template_desc,
            "icon_base64": icon_b64,
            "icon_mime": icon_mime,
            "manifest": manifest,
            "service_worker_path": sw_path,
            "zip_content": zip_bytes,  # 存储完整 ZIP
            "created_at": now,
            "updated_at": now,
        }
        
        await templates_collection.insert_one(template_doc)

        await audit_operation(
            username=username,
            request=request,
            action="创建扩展模板",
            summary=f"{username} 上传扩展模板「{template_name}」（{template_id}，ZIP {len(zip_bytes)} 字节）",
            detail={
                "template_id": template_id,
                "name": template_name,
                "zip_bytes": len(zip_bytes),
            },
        )
        
        return {
            "success": True,
            "template_id": template_id,
            "message": "模板已创建",
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建模板失败: {str(e)}")


@router.get("/extension-templates")
async def list_templates(
    q: str = Query("", description="按名称/描述模糊搜索"),
    page: int = Query(1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(10, ge=1, le=100, description="每页数量"),
):
    """列出模板（支持搜索与分页，不含 zip_content）"""
    try:
        templates_collection = db.get_collection("extension_templates")
        kw = (q or "").strip()
        filt = {}
        if kw:
            safe = re.escape(kw)
            filt = {
                "$or": [
                    {"name": {"$regex": safe, "$options": "i"}},
                    {"description": {"$regex": safe, "$options": "i"}},
                ]
            }
        total = await templates_collection.count_documents(filt)
        skip = (page - 1) * page_size
        cursor = (
            templates_collection.find(filt, {"zip_content": 0})
            .sort("created_at", -1)
            .skip(skip)
            .limit(page_size)
        )
        items = []
        async for doc in cursor:
            items.append({
                "template_id": doc.get("template_id"),
                "name": doc.get("name"),
                "description": doc.get("description"),
                "icon_base64": doc.get("icon_base64"),
                "icon_mime": doc.get("icon_mime"),
                "service_worker_path": doc.get("service_worker_path"),
                "created_at": doc.get("created_at"),
                "updated_at": doc.get("updated_at"),
            })
        return {
            "items": items,
            "page": page,
            "page_size": page_size,
            "total": total,
            "q": kw,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取模板列表失败: {str(e)}")


@router.get("/extension-templates/{template_id}")
async def get_template(template_id: str):
    """获取模板详情（不含 zip_content）"""
    try:
        templates_collection = db.get_collection("extension_templates")
        doc = await templates_collection.find_one(
            {"template_id": template_id},
            {"zip_content": 0}
        )
        if not doc:
            raise HTTPException(status_code=404, detail="模板不存在")
        return {
            "template_id": doc.get("template_id"),
            "name": doc.get("name"),
            "description": doc.get("description"),
            "icon_base64": doc.get("icon_base64"),
            "icon_mime": doc.get("icon_mime"),
            "manifest": doc.get("manifest"),
            "service_worker_path": doc.get("service_worker_path"),
            "created_at": doc.get("created_at"),
            "updated_at": doc.get("updated_at"),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取模板失败: {str(e)}")


@router.patch("/extension-templates/{template_id}")
async def update_template(
    template_id: str,
    request: Request,
    name: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    icon_file: Optional[UploadFile] = File(None),
    username: str = Depends(require_console_user),
):
    """更新模板信息（名称、描述、图标）"""
    try:
        templates_collection = db.get_collection("extension_templates")
        doc = await templates_collection.find_one({"template_id": template_id})
        if not doc:
            raise HTTPException(status_code=404, detail="模板不存在")
        
        update_data: dict = {"updated_at": datetime.now().timestamp()}
        if name is not None:
            update_data["name"] = name
        if description is not None:
            update_data["description"] = description
        if icon_file:
            icon_bytes = await icon_file.read()
            if len(icon_bytes) > 2 * 1024 * 1024:  # 2MB
                raise HTTPException(status_code=400, detail="图标文件过大")
            update_data["icon_base64"] = base64.b64encode(icon_bytes).decode("ascii")
            update_data["icon_mime"] = _sniff_image_mime(icon_bytes)
        
        await templates_collection.update_one(
            {"template_id": template_id},
            {"$set": update_data}
        )

        await audit_operation(
            username=username,
            request=request,
            action="更新扩展模板",
            summary=f"{username} 更新扩展模板 {template_id}（字段 {list(update_data.keys())}）",
            detail={"template_id": template_id, "updated_keys": list(update_data.keys())},
        )
        
        return {"success": True, "message": "模板已更新"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新模板失败: {str(e)}")


@router.delete("/extension-templates/{template_id}")
async def delete_template(
    template_id: str,
    request: Request,
    username: str = Depends(require_console_user),
):
    """删除模板"""
    try:
        templates_collection = db.get_collection("extension_templates")
        result = await templates_collection.delete_one({"template_id": template_id})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="模板不存在")
        await audit_operation(
            username=username,
            request=request,
            action="删除扩展模板",
            summary=f"{username} 删除扩展模板 {template_id}",
            detail={"template_id": template_id},
        )
        return {"success": True, "message": "模板已删除"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除模板失败: {str(e)}")


@router.get("/extension-templates/{template_id}/zip")
async def download_template_zip(template_id: str):
    """下载模板原始 ZIP（用于调试）"""
    try:
        templates_collection = db.get_collection("extension_templates")
        doc = await templates_collection.find_one(
            {"template_id": template_id},
            {"zip_content": 1}
        )
        if not doc or "zip_content" not in doc:
            raise HTTPException(status_code=404, detail="模板不存在或 ZIP 已丢失")
        
        from fastapi.responses import Response
        return Response(
            content=doc["zip_content"],
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="template-{template_id}.zip"'},
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"下载失败: {str(e)}")
