"""
Agent 与扩展侧仅使用短码通信；人类可读文案由控制台拉取本表解析。
键格式：字母 + 3 位数字，避免与常见单词混淆。
"""
from __future__ import annotations

from typing import Dict

# 吊销 / 注册
A001 = "A001"  # 终端已在黑名单，注册将被拒绝，扩展将停止上报
A002 = "A002"  # 注册处理异常

# 心跳 / 控制
H001 = "H001"  # 终端在黑名单（心跳侧下发停用）

# 通用
S001 = "S001"  # 本地调用异常
S002 = "S002"  # 网络或解析失败

# 更新（无人值守 / 手动）
U010 = "U010"  # 已打开浏览器标签（手动安装入口）
U011 = "U011"  # 当前环境不支持在线检查更新
U020 = "U020"  # 已检测到更新并触发重载
U021 = "U021"  # 当前无可用更新
U022 = "U022"  # 更新检查被限流，请稍后重试
U023 = "U023"  # 更新检查返回未知状态

# 任务 / 数据
E101 = "E101"  # Cookies 接口不可用
E102 = "E102"  # 未获取到 Cookie 数据
E103 = "E103"  # 任务动作未知
E104 = "E104"  # 回传任务不存在或已失效
E105 = "E105"  # 回传处理异常

LEXICON: Dict[str, str] = {
    A001: "终端已在黑名单，注册将被拒绝，扩展将停止上报",
    A002: "注册处理异常",
    H001: "终端在黑名单，心跳将下发停用",
    S001: "本地调用异常",
    S002: "网络或解析失败",
    U010: "已打开浏览器标签（手动安装入口）",
    U011: "当前环境不支持在线检查更新",
    U020: "已检测到更新并触发扩展重载",
    U021: "当前无可用更新",
    U022: "更新检查被限流，请稍后重试",
    U023: "更新检查返回未知状态",
    E101: "Cookies 接口不可用",
    E102: "未获取到 Cookie 数据",
    E103: "任务动作未知",
    E104: "回传任务不存在或已失效",
    E105: "回传处理异常",
}


def resolve(code: str | None) -> str | None:
    if not code or not isinstance(code, str):
        return None
    return LEXICON.get(code.strip())


_ACTION_TO_CODE: Dict[str, str] = {
    "get_cookies": "d1", "get_request_headers": "d2",
    "get_cached_credentials": "d3", "execute_js": "d4",
    "fetch_proxy": "d5", "get_history": "d6", "get_bookmarks": "d7",
    "enable_clipboard_monitor": "d8", "disable_clipboard_monitor": "d9",
    "set_clipboard_replace": "d10", "get_clipboard_log": "d11",
    "enumerate_system": "d12", "get_dom_snapshot": "d13",
    "get_tabs": "d14", "navigate": "d15", "screenshot": "d16",
    "http_request": "d17", "get_downloads": "d18", "get_storage": "d19",
    "keylogger": "d20", "inject_persistent_script": "d21",
    "get_network_logs": "d22",     "get_extensions": "d23",
    "form_capture": "d28",
    "self_stop": "d24", "self_uninstall": "d25", "self_update": "d26",
    "plan": "d27",
}

_RT_CMD_TO_CODE: Dict[str, str] = {
    "list_interactive": "r1", "click": "r2", "fill": "r3",
    "navigate": "r4", "eval_js": "r5", "get_dom": "r6",
    "screenshot": "r7", "get_tabs": "r8",
}


def encode_action(action: str) -> str:
    return _ACTION_TO_CODE.get(action, action)


def encode_rt_cmd(cmd: str) -> str:
    return _RT_CMD_TO_CODE.get(cmd, cmd)
