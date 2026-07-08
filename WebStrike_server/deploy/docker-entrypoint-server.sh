#!/bin/sh
set -e
# 默认端口与 compose 一致；具体 bind/workers/timeout 见 /app/gunicorn.conf.py（类 uWSGI 集中配置）
export WEBSTRIKE_AGENT_PORT="${WEBSTRIKE_AGENT_PORT:-8080}"
export WEB_CONCURRENCY="${WEB_CONCURRENCY:-1}"
export GUNICORN_TIMEOUT="${GUNICORN_TIMEOUT:-120}"
export GUNICORN_GRACEFUL_TIMEOUT="${GUNICORN_GRACEFUL_TIMEOUT:-30}"
exec gunicorn -c /app/gunicorn.conf.py main:app
