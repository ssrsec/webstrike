# 构建上下文：WebStrike 目录（项目根）
# 基于官方 MongoDB，统一用项目内镜像名 webstrike_db，便于加初始化脚本与版本固定

FROM mongo:7

USER root

# 首次启动且 /data/db 为空时，官方 entrypoint 会执行该目录下 .js / .sh
COPY deploy/mongo/docker-entrypoint-initdb.d/ /docker-entrypoint-initdb.d/

RUN chown -R mongodb:mongodb /docker-entrypoint-initdb.d \
    && chmod 755 /docker-entrypoint-initdb.d \
    && find /docker-entrypoint-initdb.d -type f -exec chmod 644 {} \;

# 与官方 mongo 镜像一致，运行时仍以 mongodb 用户跑 mongod
USER mongodb
