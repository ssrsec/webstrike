"""
控制台用户与站点默认配置初始化。
"""
import logging
import re
import secrets
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from core.database import db
from core.security import hash_password
from services.decoy_page_templates import (
    migrate_legacy_decoy_template_keys,
    validate_decoy_template_selector_format,
)

logger = logging.getLogger(__name__)

_LOGIN_PATH_RE = re.compile(r"^/[a-zA-Z0-9/_-]{1,80}$")


def validate_login_path(path: str) -> bool:
    return bool(path and _LOGIN_PATH_RE.match(path))


def validate_decoy_template(name: str) -> bool:
    """格式校验：nginx 或 Mongo ObjectId 字符串（是否存在在写库时另验）。"""
    return validate_decoy_template_selector_format(str(name or ""))


def _print_initial_credentials(username: str, password: str) -> None:
    sep = "=" * 60
    text = "\n".join(
        [
            sep,
            " WebStrike 控制台：已创建初始管理员（首次启动）",
            f" 用户名: {username}",
            f" 密码:   {password}",
            " 请立即登录后在「系统设置」中修改密码。",
            sep,
        ]
    )
    print(text, flush=True)
    logger.info("WebStrike: 已创建初始控制台用户（完整提示见上方标准输出）")


async def ensure_console_ready() -> None:
    # Gunicorn 多 worker 会并发跑 lifespan：count==0 与 insert 之间可能产生竞态，须捕获重复键
    users = db.get_collection("console_users")
    count = await users.count_documents({})
    if count == 0:
        un = "admin"
        pwd = secrets.token_urlsafe(16)
        try:
            await users.insert_one(
                {
                    "username": un,
                    "password_hash": hash_password(pwd),
                    "created_at": datetime.now(timezone.utc).timestamp(),
                }
            )
            _print_initial_credentials(un, pwd)
        except DuplicateKeyError:
            logger.info("初始管理员已由其他 worker 创建，跳过")

    coll = db.get_collection("console_site_settings")
    now_ts = datetime.now(timezone.utc).timestamp()
    await coll.update_one(
        {"_id": "default"},
        {
            "$setOnInsert": {
                "login_path_hidden": False,
                "anonymous_root_redirect_url": None,
                "login_path": "/login",
                "decoy_template": "nginx",
                "updated_at": now_ts,
            }
        },
        upsert=True,
    )
    await migrate_legacy_decoy_template_keys()
