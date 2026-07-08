"""
枚举本机（运行后端的机器）IPv4 地址，供控制台「生成 Agent」下拉合并展示。
纯标准库 + 可选调用系统 `ip` 命令（Linux/macOS 常见）。
"""
from __future__ import annotations

import re
import shutil
import socket
import subprocess
from typing import Set

_RE_IPV4 = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
_RE_INET_IP = re.compile(r"\binet (\d{1,3}(?:\.\d{1,3}){3})/")
_RE_IFCONFIG_IP = re.compile(r"(?:inet |inet addr:)(\d{1,3}(?:\.\d{1,3}){3})\b")


def _add_ip(ips: Set[str], ip: str) -> None:
    ip = (ip or "").strip()
    if not ip or ip.startswith("127."):
        return
    if _RE_IPV4.match(ip):
        parts = [int(x) for x in ip.split(".")]
        if any(x > 255 for x in parts):
            return
        ips.add(ip)


def _from_getaddrinfo() -> Set[str]:
    out: Set[str] = set()
    try:
        hn = socket.gethostname()
        for info in socket.getaddrinfo(hn, None, socket.AF_INET, socket.SOCK_STREAM):
            _add_ip(out, info[4][0])
    except OSError:
        pass
    return out


def _from_udp_route() -> Set[str]:
    """通过默认路由选出的本机出口地址（通常有一条内网或公网 IP）。"""
    out: Set[str] = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            _add_ip(out, s.getsockname()[0])
        finally:
            s.close()
    except OSError:
        pass
    return out


def _from_ip_command() -> Set[str]:
    """解析 `ip -4 addr show`（无该命令时跳过）。"""
    out: Set[str] = set()
    ip_bin = shutil.which("ip")
    if not ip_bin:
        return out
    try:
        raw = subprocess.check_output(
            [ip_bin, "-4", "addr", "show"],
            stderr=subprocess.DEVNULL,
            timeout=3,
            text=True,
        )
        for m in _RE_INET_IP.finditer(raw):
            _add_ip(out, m.group(1))
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        pass
    return out


def _from_ifconfig() -> Set[str]:
    """macOS / 部分环境存在 ifconfig。"""
    out: Set[str] = set()
    ifc = shutil.which("ifconfig")
    if not ifc:
        return out
    try:
        raw = subprocess.check_output([ifc], stderr=subprocess.DEVNULL, timeout=4, text=True)
        for m in _RE_IFCONFIG_IP.finditer(raw):
            _add_ip(out, m.group(1))
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        pass
    return out


def collect_host_ipv4_candidates() -> list[str]:
    """合并多来源，去重排序。"""
    ips: Set[str] = set()
    ips |= _from_getaddrinfo()
    ips |= _from_udp_route()
    ips |= _from_ip_command()
    ips |= _from_ifconfig()
    return sorted(ips)
