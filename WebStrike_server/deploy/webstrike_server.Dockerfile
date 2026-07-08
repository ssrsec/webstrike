# 构建上下文：WebStrike 目录（项目根）
# 后端代码经 install.sh / export_release.sh 暂存到 backend/dist/（明文，排除 venv/缓存/密钥/数据），
# 构建前请先执行 ./install.sh build 或 ./scripts/export_release.sh 生成该目录。

FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple \
    PIP_TRUSTED_HOST=pypi.tuna.tsinghua.edu.cn

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# backend/dist 由 install.sh / export_release.sh 生成（明文后端代码 + data/keys）
COPY backend/dist/ /app/

# 管理端「下载操作员扩展 ZIP」依赖此目录（不在 backend/dist 内）
COPY operator-extension/ /app/operator-extension/

# 管理端「下载 MITM 工具包 ZIP」：本机代理 Python 包（CA 仍由操作员首次运行时本地生成）
COPY operator_mitm_proxy/ /app/operator_mitm_proxy/

# 必选：构建前将 GeoLite2-City.mmdb 放到 backend/data/geoip/
COPY backend/data/geoip/GeoLite2-City.mmdb /app/data/geoip/GeoLite2-City.mmdb

RUN pip install --no-cache-dir -r /app/requirements.txt

COPY deploy/gunicorn.conf.py /app/gunicorn.conf.py
COPY deploy/docker-entrypoint-server.sh /docker-entrypoint-server.sh
RUN chmod +x /docker-entrypoint-server.sh

# 默认与 WEBSTRIKE_AGENT_PORT 一致（8080）
EXPOSE 8080

ENTRYPOINT ["/docker-entrypoint-server.sh"]
