# Gunicorn 集中配置（类似 uWSGI 的 ini：绑定、worker、超时等均在此维护）。
# Gunicorn 官方推荐 Python 配置文件；原生不支持 .ini，若必须用 ini 可另写 shell 解析后 export 环境变量。
# 容器内启动：gunicorn -c /app/gunicorn.conf.py main:app
import os

bind = f"0.0.0.0:{os.environ.get('WEBSTRIKE_AGENT_PORT', '8080').strip() or '8080'}"

# WebSocket Hub 在进程内：须保持 1，勿在未改架构前提高
_workers = os.environ.get("WEB_CONCURRENCY", "1").strip() or "1"
try:
    workers = max(1, int(_workers))
except ValueError:
    workers = 1

worker_class = "uvicorn.workers.UvicornWorker"
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "120") or "120")
graceful_timeout = int(os.environ.get("GUNICORN_GRACEFUL_TIMEOUT", "30") or "30")
keepalive = int(os.environ.get("GUNICORN_KEEPALIVE", "75") or "75")

accesslog = "-"
errorlog = "-"
capture_output = True

# 与 WEBSTRIKE_LOG_LEVEL 对齐，便于 worker 内 logging 与 gunicorn 自身级别一致（docker logs）
_gl = (os.environ.get("GUNICORN_LOG_LEVEL") or os.environ.get("WEBSTRIKE_LOG_LEVEL") or "info").strip().lower()
loglevel = _gl if _gl in ("debug", "info", "warning", "error", "critical") else "info"
