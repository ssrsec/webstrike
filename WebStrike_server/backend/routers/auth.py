"""
控制台账号登录：口令经 AES-256-GCM 密文传输（一次性 login_sid）；存库为 bcrypt；会话为 JWT。
"""
from fastapi import APIRouter, Depends, HTTPException, status
from starlette.requests import Request
from pydantic import BaseModel, Field

from core.database import db
from core.security import create_access_token, hash_password, verify_password
from deps.auth import require_console_user
from services.login_transport_aes import decrypt_login_password_aes
from services.audit_log import append_audit_log, client_ip_from_request

router = APIRouter(prefix="/auth", tags=["Console Auth"])


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    """与 GET /public/login-crypto 返回的 login_sid 对应"""
    login_sid: str = Field(..., min_length=8, max_length=128)
    """Base64( nonce_12 || ciphertext+tag )，Web Crypto AES-GCM"""
    password_enc_b64: str = Field(..., min_length=8, max_length=8192)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MeResponse(BaseModel):
    username: str


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=256)


@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, request: Request):
    ua = request.headers.get("user-agent") or ""
    ip = client_ip_from_request(request)
    uname = body.username.strip()
    try:
        plain_password = decrypt_login_password_aes(body.login_sid, body.password_enc_b64)
    except ValueError:
        await append_audit_log(
            category="login",
            action="登录失败",
            username=uname,
            client_ip=ip,
            user_agent=ua,
            detail={
                "reason": "decrypt_failed",
                "message": "登录密文无效或 login_sid 过期",
            },
            summary=f"用户 {uname} 登录失败：密文解密失败",
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="登录密文无效，请刷新页面后重试",
        )
    coll = db.get_collection("console_users")
    doc = await coll.find_one({"username": uname})
    if not doc or not verify_password(plain_password, doc.get("password_hash", "")):
        await append_audit_log(
            category="login",
            action="登录失败",
            username=uname,
            client_ip=ip,
            user_agent=ua,
            detail={
                "reason": "invalid_credentials",
                "message": "用户名或密码错误",
            },
            summary=f"用户 {uname} 登录失败：凭据错误",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )
    token = create_access_token(subject=doc["username"])
    await append_audit_log(
        category="login",
        action="登录成功",
        username=doc["username"],
        client_ip=ip,
        user_agent=ua,
        detail={
            "message": "登录成功",
            "token_ttl_minutes_hint": "见服务端 JWT 配置",
        },
        summary=f"用户 {doc['username']} 登录成功（IP {ip or '未知'}）",
    )
    return LoginResponse(access_token=token)


@router.get("/me", response_model=MeResponse)
async def me(username: str = Depends(require_console_user)):
    return MeResponse(username=username)


@router.post("/logout")
async def logout(request: Request, username: str = Depends(require_console_user)):
    """记录注销审计；JWT 无服务端黑名单，令牌在过期前仍可用（客户端应丢弃 token）。"""
    await append_audit_log(
        category="login",
        action="退出登录",
        username=username,
        client_ip=client_ip_from_request(request),
        user_agent=request.headers.get("user-agent") or "",
        detail={
            "message": "用户主动注销",
            "note": "JWT 在过期前仍有效；请在客户端清除令牌",
        },
        summary=f"用户 {username} 注销登录",
    )
    return {"ok": True}


@router.post("/change-password")
async def change_password(
    body: ChangePasswordRequest,
    request: Request,
    username: str = Depends(require_console_user),
):
    if body.new_password == body.current_password:
        raise HTTPException(status_code=400, detail="新密码不能与当前密码相同")
    coll = db.get_collection("console_users")
    doc = await coll.find_one({"username": username})
    if not doc or not verify_password(body.current_password, doc.get("password_hash", "")):
        raise HTTPException(status_code=400, detail="当前密码错误")
    await coll.update_one(
        {"username": username},
        {"$set": {"password_hash": hash_password(body.new_password)}},
    )
    await append_audit_log(
        category="auth",
        action="修改密码",
        username=username,
        client_ip=client_ip_from_request(request),
        user_agent=request.headers.get("user-agent") or "",
        detail={"message": "控制台用户已修改登录密码"},
        summary=f"用户 {username} 修改了登录密码",
    )
    return {"ok": True, "message": "密码已更新，请重新登录"}
