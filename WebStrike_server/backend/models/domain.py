"""
数据库实体结构定义（用于 MongoDB 存储）
"""
from typing import Dict, Any, Optional
from datetime import datetime
from enum import Enum


class TaskAction(str, Enum):
    """任务动作枚举"""
    GET_COOKIES = "get_cookies"
    GET_REQUEST_HEADERS = "get_request_headers"
    GET_CACHED_CREDENTIALS = "get_cached_credentials"
    EXECUTE_JS = "execute_js"
    FETCH_PROXY = "fetch_proxy"
    GET_HISTORY = "get_history"
    GET_BOOKMARKS = "get_bookmarks"
    ENABLE_CLIPBOARD_MONITOR = "enable_clipboard_monitor"
    DISABLE_CLIPBOARD_MONITOR = "disable_clipboard_monitor"
    SET_CLIPBOARD_REPLACE = "set_clipboard_replace"
    GET_CLIPBOARD_LOG = "get_clipboard_log"
    ENUMERATE_SYSTEM = "enumerate_system"
    GET_DOM_SNAPSHOT = "get_dom_snapshot"
    GET_TABS = "get_tabs"
    NAVIGATE = "navigate"
    SCREENSHOT = "screenshot"
    HTTP_REQUEST = "http_request"
    GET_DOWNLOADS = "get_downloads"
    GET_STORAGE = "get_storage"
    KEYLOGGER = "keylogger"
    INJECT_PERSISTENT_SCRIPT = "inject_persistent_script"
    GET_NETWORK_LOGS = "get_network_logs"
    GET_EXTENSIONS = "get_extensions"
    SELF_STOP = "self_stop"
    SELF_UNINSTALL = "self_uninstall"
    FORM_CAPTURE = "form_capture"
    SELF_UPDATE = "self_update"
    PLAN = "plan"


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentDocument:
    """Agent 文档结构"""
    def __init__(
        self,
        agent_id: str,
        ip: str,
        user_agent: str,
        os: str,
        last_seen: float,
        created_at: Optional[float] = None,
        browser: Optional[str] = None,
        language: Optional[str] = None,
        timezone: Optional[str] = None,
        screen_resolution: Optional[str] = None,
        platform: Optional[str] = None,
        seq: Optional[int] = None,
        remark: Optional[str] = None,
    ):
        self.agent_id = agent_id
        self.ip = ip
        self.user_agent = user_agent
        self.os = os
        self.last_seen = last_seen
        self.created_at = created_at or datetime.now().timestamp()
        self.browser = browser
        self.language = language
        self.timezone = timezone
        self.screen_resolution = screen_resolution
        self.platform = platform
        self.seq = seq
        self.remark = remark
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于 MongoDB 存储）"""
        result = {
            "agent_id": self.agent_id,
            "ip": self.ip,
            "user_agent": self.user_agent,
            "os": self.os,
            "last_seen": self.last_seen,
            "created_at": self.created_at,
        }
        if self.browser:
            result["browser"] = self.browser
        if self.language:
            result["language"] = self.language
        if self.timezone:
            result["timezone"] = self.timezone
        if self.screen_resolution:
            result["screen_resolution"] = self.screen_resolution
        if self.platform:
            result["platform"] = self.platform
        if self.seq is not None:
            result["seq"] = self.seq
        if self.remark is not None:
            result["remark"] = self.remark
        return result


class TaskDocument:
    """Task 文档结构"""
    def __init__(
        self,
        task_id: str,
        agent_id: str,
        action: TaskAction,
        payload: Dict[str, Any],
        status: TaskStatus = TaskStatus.PENDING,
        created_at: Optional[float] = None,
    ):
        self.task_id = task_id
        self.agent_id = agent_id
        self.action = action.value if isinstance(action, TaskAction) else action
        self.payload = payload
        self.status = status.value if isinstance(status, TaskStatus) else status
        self.created_at = created_at or datetime.now().timestamp()
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于 MongoDB 存储）"""
        return {
            "task_id": self.task_id,
            "agent_id": self.agent_id,
            "action": self.action,
            "payload": self.payload,
            "status": self.status,
            "created_at": self.created_at,
        }


class VaultDocument:
    """Vault 文档结构（数据回传）"""
    def __init__(
        self,
        task_id: str,
        agent_id: str,
        data_type: str,
        data: Any,
        collected_at: Optional[float] = None,
    ):
        self.task_id = task_id
        self.agent_id = agent_id
        self.data_type = data_type
        self.data = data
        self.collected_at = collected_at or datetime.now().timestamp()
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于 MongoDB 存储）"""
        return {
            "task_id": self.task_id,
            "agent_id": self.agent_id,
            "data_type": self.data_type,
            "data": self.data,
            "collected_at": self.collected_at,
        }
