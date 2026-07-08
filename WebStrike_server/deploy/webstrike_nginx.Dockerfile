# 构建上下文：WebStrike 目录（项目根）
FROM node:20-alpine AS frontend-build

# 国内加速（与 pip 清华源对应）；海外构建可临时覆盖：docker build --build-arg NPM_REGISTRY=https://registry.npmjs.org
ARG NPM_REGISTRY=https://registry.npmmirror.com
ENV NPM_CONFIG_REGISTRY=${NPM_REGISTRY}

# frontend 的 prebuild 为：node ../scripts/pack-agent.mjs
# 脚本内 root = 仓库根，需 agent/ + scripts/pack-agent.mjs；esbuild 为 frontend devDependency，
# pack-agent.mjs 从 frontend 包解析，故只需把 agent/ 与脚本拷入构建上下文。
WORKDIR /ws
COPY agent ./agent
COPY scripts/pack-agent.mjs ./scripts/

WORKDIR /ws/frontend
COPY frontend/package.json ./
# 勿用 npm ci：package-lock 的 integrity 常与 npmmirror 实际 tarball 不一致导致 EINTEGRITY；
# package.json 已固定 typescript 等版本，镜像内 npm install 即可。
RUN npm install
COPY frontend/ ./
# 生产默认走同源 /api（由 Nginx 反代）；勿指向后端容器端口
ENV VITE_API_HTTP_ORIGIN=
RUN npm run build

FROM nginx:1.27-alpine
RUN apk add --no-cache openssl
COPY deploy/nginx.default.conf.in /etc/nginx/conf.d/default.conf.in
COPY deploy/docker-entrypoint-webstrike-nginx.sh /docker-entrypoint-webstrike-nginx.sh
RUN chmod +x /docker-entrypoint-webstrike-nginx.sh
COPY --from=frontend-build /ws/frontend/dist /usr/share/nginx/html
ENTRYPOINT ["/docker-entrypoint-webstrike-nginx.sh"]
CMD ["nginx", "-g", "daemon off;"]
# 默认与 WEBSTRIKE_CONSOLE_PORT 一致；实际监听由启动时 sed 写入 default.conf
EXPOSE 65535
