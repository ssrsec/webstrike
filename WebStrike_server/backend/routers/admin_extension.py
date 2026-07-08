"""Admin：扩展打包、本机网络与 C2 候选、传输密钥嵌入"""
import io
import os
import tempfile
import time
import zipfile
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from urllib.parse import quote

from core.database import db
from services.agent_transport_crypto import (
    get_transport_key_b64_for_embedding,
    is_agent_transport_enc_enabled,
)
from services.host_ipv4 import collect_host_ipv4_candidates

from routers.admin_common import (
    _MAX_AGENT_PACK_ZIP_BYTES,
    _resolve_extension_crx_private_key_path,
    _safe_download_basename,
    operator_extension_source_dir,
)

router = APIRouter()


@router.get("/operator-extension/zip")
async def download_operator_extension_zip():
    """打包仓库内 operator-extension 目录为 ZIP，供操作员安装（需登录控制台）。"""
    ext_dir = operator_extension_source_dir()
    if not ext_dir or not ext_dir.is_dir():
        raise HTTPException(status_code=404, detail="operator-extension 目录不存在")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in ext_dir.rglob("*"):
            if p.is_file():
                zf.write(p, p.relative_to(ext_dir))
    buf.seek(0)
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="webstrike-operator-extension.zip"'
        },
    )


@router.get("/agent-extension/crx-pack-status")
async def agent_extension_crx_pack_status():
    """是否已配置 CRX 打包私钥（生成页用于启用「下载 CRX」）。"""
    key = _resolve_extension_crx_private_key_path()
    return {"enabled": key is not None}


@router.post("/agent-extension/pack-crx")
async def agent_extension_pack_crx(
    file: UploadFile = File(...),
    basename: str = Form(""),
):
    """
    将控制台生成的扩展 ZIP（Manifest V3 目录打包）转为 CRX3。
    需配置 EXTENSION_CRX_PRIVATE_KEY_PATH；私钥仅驻留服务端，勿提交仓库。
    """
    key_path = _resolve_extension_crx_private_key_path()
    if not key_path:
        raise HTTPException(
            status_code=503,
            detail="未配置 EXTENSION_CRX_PRIVATE_KEY_PATH 或文件不存在，无法打包 CRX",
        )
    raw = await file.read()
    if len(raw) > _MAX_AGENT_PACK_ZIP_BYTES:
        raise HTTPException(status_code=413, detail="ZIP 超过大小限制（80MB）")
    if not zipfile.is_zipfile(io.BytesIO(raw)):
        raise HTTPException(status_code=400, detail="上传文件不是有效的 ZIP")

    zip_tmp: Optional[str] = None
    crx_tmp: Optional[str] = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as zf:
            zf.write(raw)
            zip_tmp = zf.name
        fd, crx_tmp = tempfile.mkstemp(suffix=".crx")
        os.close(fd)
        try:
            from crx3.creator import create_crx_file
        except ImportError as e:
            raise HTTPException(
                status_code=501,
                detail="服务端未安装 crx3 依赖，请在后端环境执行 pip install -r requirements.txt",
            ) from e
        try:
            create_crx_file(zip_tmp, str(key_path), crx_tmp)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"CRX 打包失败: {e}") from e
        with open(crx_tmp, "rb") as cf:
            crx_bytes = cf.read()
    finally:
        for p in (zip_tmp, crx_tmp):
            if p and os.path.isfile(p):
                try:
                    os.unlink(p)
                except OSError:
                    pass

    base = _safe_download_basename(basename)
    fname = f"{base}-{int(time.time() * 1000)}.crx"
    quoted = quote(fname)
    return Response(
        content=crx_bytes,
        media_type="application/x-chrome-extension",
        headers={
            "Content-Disposition": f"attachment; filename=\"{fname}\"; filename*=UTF-8''{quoted}",
        },
    )


@router.get("/host-ipv4-candidates")
async def host_ipv4_candidates():
    """
    运行后端的机器上的 IPv4 列表（多网卡 / ip 命令 / ifconfig），供生成页与 WebRTC 结果合并。
    控制台通过局域网 IP 访问后端时，可把此处地址填给 Agent 作为 C2。
    """
    return {"items": collect_host_ipv4_candidates()}


@router.get("/c2-host-candidates")
async def get_c2_host_candidates():
    """
    读取已保存的 C2 主机地址候选列表（从数据库 runtime_settings）。
    用于生成 Agent 页面的下拉选项，避免每次打开都重新检测。
    """
    col = db.get_collection("runtime_settings")
    doc = await col.find_one({"_id": "c2_host_candidates"})
    if doc and isinstance(doc.get("items"), list):
        return {"items": doc["items"]}
    return {"items": []}


@router.post("/c2-host-candidates")
async def save_c2_host_candidates(body: dict):
    """
    保存 C2 主机地址候选列表到数据库（检测完成后调用）。
    body: { "items": ["192.168.1.5:8080", "localhost:8080", ...] }
    """
    import time as time_mod

    items = body.get("items", [])
    if not isinstance(items, list):
        raise HTTPException(status_code=400, detail="items 必须是数组")
    col = db.get_collection("runtime_settings")
    await col.update_one(
        {"_id": "c2_host_candidates"},
        {
            "$set": {
                "items": items,
                "updated_at": time_mod.time(),
            }
        },
        upsert=True,
    )
    return {"success": True, "saved_count": len(items)}


@router.get("/agent-transport-embed")
async def agent_transport_embed():
    """
    生成扩展时嵌入的 HTTP 传输密钥（与 AGENT_TRANSPORT_ENC / 密钥源一致）。
    未配置 AGENT_TRANSPORT_KEY_B64 时由 MongoDB 自动生成，此处返回同一 Base64。
    """
    return {
        "transport_enc": is_agent_transport_enc_enabled(),
        "key_b64": get_transport_key_b64_for_embedding(),
    }
