"""
将控制台友好的 action+payload 规范化为 Agent 仅识别的 opcode 计划（payload 仅存数字与参数 JSON）。
Agent 侧只执行 runPlan，不依赖明文字符串动作名（旧库中仍可能存字符串 action，由 Agent 兼容）。
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Tuple

from models.schemas import TaskAction

# —— Opcode 表（与 Agent background.js PRIMITIVES 对齐）——
OP_GET_COOKIES = 1
OP_EXECUTE_JS = 2
OP_FETCH_PROXY = 3
OP_GET_HISTORY = 4
OP_GET_BOOKMARKS = 5
OP_ENABLE_CLIPBOARD_MONITOR = 6
OP_DISABLE_CLIPBOARD_MONITOR = 7
OP_SET_CLIPBOARD_REPLACE = 8
OP_GET_CLIPBOARD_LOG = 9
OP_ENUMERATE_SYSTEM = 10
OP_GET_DOM_SNAPSHOT = 11
OP_GET_TABS = 12
OP_NAVIGATE = 13
OP_SCREENSHOT = 14
OP_HTTP_REQUEST = 15
OP_GET_DOWNLOADS = 16
OP_GET_STORAGE = 17
OP_KEYLOGGER = 18
OP_INJECT_PERSISTENT_SCRIPT = 19
OP_GET_NETWORK_LOGS = 20
OP_GET_EXTENSIONS = 21
OP_GET_REQUEST_HEADERS = 22
OP_FORM_CAPTURE = 23
OP_SELF_STOP = 90
OP_SELF_UNINSTALL = 91
OP_SELF_UPDATE = 92

ALLOWED_OPCODES = frozenset(
    {
        OP_GET_COOKIES,
        OP_EXECUTE_JS,
        OP_FETCH_PROXY,
        OP_GET_HISTORY,
        OP_GET_BOOKMARKS,
        OP_ENABLE_CLIPBOARD_MONITOR,
        OP_DISABLE_CLIPBOARD_MONITOR,
        OP_SET_CLIPBOARD_REPLACE,
        OP_GET_CLIPBOARD_LOG,
        OP_ENUMERATE_SYSTEM,
        OP_GET_DOM_SNAPSHOT,
        OP_GET_TABS,
        OP_NAVIGATE,
        OP_SCREENSHOT,
        OP_HTTP_REQUEST,
        OP_GET_DOWNLOADS,
        OP_GET_STORAGE,
        OP_KEYLOGGER,
        OP_INJECT_PERSISTENT_SCRIPT,
        OP_GET_NETWORK_LOGS,
        OP_FORM_CAPTURE,
        OP_GET_EXTENSIONS,
        OP_GET_REQUEST_HEADERS,
        OP_SELF_STOP,
        OP_SELF_UNINSTALL,
        OP_SELF_UPDATE,
    }
)

OPCODE_LABELS: Dict[int, str] = {
    OP_GET_COOKIES: "get_cookies",
    OP_EXECUTE_JS: "execute_js",
    OP_FETCH_PROXY: "fetch_proxy",
    OP_GET_HISTORY: "get_history",
    OP_GET_BOOKMARKS: "get_bookmarks",
    OP_ENABLE_CLIPBOARD_MONITOR: "enable_clipboard_monitor",
    OP_DISABLE_CLIPBOARD_MONITOR: "disable_clipboard_monitor",
    OP_SET_CLIPBOARD_REPLACE: "set_clipboard_replace",
    OP_GET_CLIPBOARD_LOG: "get_clipboard_log",
    OP_ENUMERATE_SYSTEM: "enumerate_system",
    OP_GET_DOM_SNAPSHOT: "get_dom_snapshot",
    OP_GET_TABS: "get_tabs",
    OP_NAVIGATE: "navigate",
    OP_SCREENSHOT: "screenshot",
    OP_HTTP_REQUEST: "http_request",
    OP_GET_DOWNLOADS: "get_downloads",
    OP_GET_STORAGE: "get_storage",
    OP_KEYLOGGER: "keylogger",
    OP_INJECT_PERSISTENT_SCRIPT: "inject_persistent_script",
    OP_GET_NETWORK_LOGS: "get_network_logs",
    OP_GET_EXTENSIONS: "get_extensions",
    OP_GET_REQUEST_HEADERS: "get_request_headers",
    OP_FORM_CAPTURE: "form_capture",
    OP_SELF_STOP: "self_stop",
    OP_SELF_UNINSTALL: "self_uninstall",
    OP_SELF_UPDATE: "self_update",
}


def _passthrough(p: Dict[str, Any]) -> Dict[str, Any]:
    return dict(p) if p else {}


def _js_only(p: Dict[str, Any]) -> Dict[str, Any]:
    return {"code": p.get("code"), "tab_id": p.get("tab_id")}


_ACTION_MAP: Dict[TaskAction, Tuple[int, Callable[[Dict[str, Any]], Dict[str, Any]]]] = {
    TaskAction.GET_COOKIES: (OP_GET_COOKIES, lambda p: {}),
    TaskAction.GET_REQUEST_HEADERS: (OP_GET_REQUEST_HEADERS, _passthrough),
    TaskAction.EXECUTE_JS: (OP_EXECUTE_JS, _js_only),
    TaskAction.FETCH_PROXY: (OP_FETCH_PROXY, lambda p: {}),
    TaskAction.GET_HISTORY: (OP_GET_HISTORY, _passthrough),
    TaskAction.GET_BOOKMARKS: (OP_GET_BOOKMARKS, lambda p: {}),
    TaskAction.ENABLE_CLIPBOARD_MONITOR: (OP_ENABLE_CLIPBOARD_MONITOR, lambda p: {}),
    TaskAction.DISABLE_CLIPBOARD_MONITOR: (OP_DISABLE_CLIPBOARD_MONITOR, lambda p: {}),
    TaskAction.SET_CLIPBOARD_REPLACE: (OP_SET_CLIPBOARD_REPLACE, _passthrough),
    TaskAction.GET_CLIPBOARD_LOG: (OP_GET_CLIPBOARD_LOG, _passthrough),
    TaskAction.ENUMERATE_SYSTEM: (OP_ENUMERATE_SYSTEM, _passthrough),
    TaskAction.GET_DOM_SNAPSHOT: (OP_GET_DOM_SNAPSHOT, _passthrough),
    TaskAction.GET_TABS: (OP_GET_TABS, lambda p: {}),
    TaskAction.NAVIGATE: (OP_NAVIGATE, _passthrough),
    TaskAction.SCREENSHOT: (OP_SCREENSHOT, _passthrough),
    TaskAction.HTTP_REQUEST: (OP_HTTP_REQUEST, _passthrough),
    TaskAction.GET_DOWNLOADS: (OP_GET_DOWNLOADS, _passthrough),
    TaskAction.GET_STORAGE: (OP_GET_STORAGE, _passthrough),
    TaskAction.KEYLOGGER: (OP_KEYLOGGER, _passthrough),
    TaskAction.INJECT_PERSISTENT_SCRIPT: (OP_INJECT_PERSISTENT_SCRIPT, _passthrough),
    TaskAction.GET_NETWORK_LOGS: (OP_GET_NETWORK_LOGS, _passthrough),
    TaskAction.GET_EXTENSIONS: (OP_GET_EXTENSIONS, _passthrough),
    TaskAction.FORM_CAPTURE: (OP_FORM_CAPTURE, _passthrough),
    TaskAction.SELF_STOP: (OP_SELF_STOP, _passthrough),
    TaskAction.SELF_UNINSTALL: (OP_SELF_UNINSTALL, _passthrough),
    TaskAction.SELF_UPDATE: (OP_SELF_UPDATE, _passthrough),
}


def build_plan_payload(action: TaskAction, payload: Dict[str, Any]) -> Dict[str, Any]:
    """生成写入 Mongo 的 plan payload（含 _meta 供控制台展示，Agent 忽略未知字段）。"""
    if action == TaskAction.GET_CACHED_CREDENTIALS:
        args = _passthrough(payload or {})
        args = {k: v for k, v in args.items() if v is not None}
        plan = {
            "v": 1,
            "s": [
                {"c": OP_GET_COOKIES, "a": {}},
                {"c": OP_GET_REQUEST_HEADERS, "a": args},
            ],
        }
        return {
            "plan": plan,
            "_meta": {
                "sa": action.value,
                "steps": ["get_cookies", "get_request_headers"],
            },
        }
    if action not in _ACTION_MAP:
        raise ValueError(f"unsupported action: {action}")
    op, argfn = _ACTION_MAP[action]
    args = argfn(payload or {})
    # 去掉 None 值，减小体积
    args = {k: v for k, v in args.items() if v is not None}
    plan = {"v": 1, "s": [{"c": op, "a": args}]}
    return {"plan": plan, "_meta": {"sa": action.value}}


def validate_plan(plan: Dict[str, Any]) -> bool:
    pl = plan.get("plan") if "plan" in plan else plan
    if not isinstance(pl, dict) or pl.get("v") != 1:
        return False
    steps = pl.get("s")
    if not isinstance(steps, list) or not steps:
        return False
    for step in steps:
        if not isinstance(step, dict):
            return False
        c = step.get("c")
        if c not in ALLOWED_OPCODES:
            return False
        if "a" in step and step["a"] is not None and not isinstance(step["a"], dict):
            return False
    return True


def steps_for_agent(stored_payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """从库文档 payload 取出纯执行结构（不含 _meta）。"""
    pl = stored_payload.get("plan")
    if not isinstance(pl, dict):
        return []
    return list(pl.get("s") or [])
