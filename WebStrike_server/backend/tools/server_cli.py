"""
容器内运维 CLI（须 docker exec 执行，不提供 HTTP 入口）。

  docker exec -it webstrike_server python -m tools.server_cli reset-admin
  docker exec -it webstrike_server python -m tools.server_cli reset-admin '新密码'
  docker exec -it webstrike_server python -m tools.server_cli reset-site-config
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import io
import os
import secrets
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def _connect_db_quiet(db_obj) -> None:
    """运维 CLI 下静默数据库连接日志，只保留业务输出。"""
    with contextlib.redirect_stdout(io.StringIO()):
        await db_obj.connect()


async def _disconnect_db_quiet(db_obj) -> None:
    with contextlib.redirect_stdout(io.StringIO()):
        await db_obj.disconnect()


async def _reset_admin(new_password: str) -> int:
    from core.database import db
    from core.security import hash_password

    await _connect_db_quiet(db)
    try:
        un = "admin"
        coll = db.get_collection("console_users")
        doc = await coll.find_one({"username": un})
        if not doc:
            print(f"未找到用户 {un!r}，请确认数据库。", flush=True)
            return 2
        pwd = (new_password or "").strip()
        if not pwd:
            pwd = secrets.token_urlsafe(18)
            print("已生成随机新密码（请立即保存）：", flush=True)
            print(pwd, flush=True)
        await coll.update_one({"username": un}, {"$set": {"password_hash": hash_password(pwd)}})
        print(f"用户 {un!r} 密码已重置。", flush=True)
        return 0
    finally:
        await _disconnect_db_quiet(db)


async def _reset_site_config() -> int:
    from core.database import db

    await _connect_db_quiet(db)
    try:
        coll = db.get_collection("console_site_settings")
        await coll.replace_one(
            {"_id": "default"},
            {
                "_id": "default",
                "login_path_hidden": False,
                "anonymous_root_redirect_url": None,
                "login_path": "/login",
                "decoy_template": "nginx",
                "updated_at": datetime.now(timezone.utc).timestamp(),
            },
            upsert=True,
        )
        print("已重置控制台站点策略（登录入口隐藏、登录路径、根路径重定向）。", flush=True)
        return 0
    finally:
        await _disconnect_db_quiet(db)


def main() -> None:
    p = argparse.ArgumentParser(description="WebStrike 服务端运维 CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_admin = sub.add_parser("reset-admin", help="重置 admin 密码")
    p_admin.add_argument(
        "password",
        nargs="?",
        default="",
        help="新密码；省略则随机生成并打印到终端",
    )

    sub.add_parser("reset-site-config", help="重置站点策略为默认")

    args = p.parse_args()
    if args.cmd == "reset-admin":
        rc = asyncio.run(_reset_admin(getattr(args, "password", "")))
    elif args.cmd == "reset-site-config":
        rc = asyncio.run(_reset_site_config())
    else:
        rc = 1
    raise SystemExit(rc)


if __name__ == "__main__":
    main()
