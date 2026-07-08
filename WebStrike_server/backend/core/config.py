"""
WebStrike 后端配置（不读取 .env 文件；Compose 仅注入 Mongo 等少量容器环境变量）。
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List
from urllib.parse import quote_plus


class Settings(BaseSettings):
    """应用配置"""

    model_config = SettingsConfigDict(case_sensitive=True, env_file=None)

    MONGODB_USERNAME: str = ""
    MONGODB_PASSWORD: str = ""
    MONGODB_HOST: str = "127.0.0.1"
    MONGODB_PORT: int = 27017
    MONGODB_DB_NAME: str = "webstrike"

    @property
    def MONGODB_URI(self) -> str:
        user = (self.MONGODB_USERNAME or "").strip()
        pwd = (self.MONGODB_PASSWORD or "").strip()
        if user and pwd:
            username = quote_plus(user)
            password = quote_plus(pwd)
            return f"mongodb://{username}:{password}@{self.MONGODB_HOST}:{self.MONGODB_PORT}"
        return f"mongodb://{self.MONGODB_HOST}:{self.MONGODB_PORT}"

    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    # 生产控制台经 Nginx 同源访问时，常见为 http(s)://主机:8080 等；扩展 fetch 可能带 chrome-extension:// 源（防御性放行）
    CORS_ALLOW_ORIGIN_REGEX: str = r"(https?://[\w\.\-]+(?::\d+)?|chrome-extension://[\w\-]+)$"

    API_V1_PREFIX: str = "/api/v1"

    # 与 Compose 中 Agent 通信宿主机/容器端口一致（生产由环境变量注入，如 8080）；本地裸跑未设时默认 8000
    WEBSTRIKE_AGENT_PORT: int = 8000

    AGENT_HTTP_PREFIX: str = "v7-k2"
    AGENT_EP_REGISTER: str = "a9"
    AGENT_EP_HEARTBEAT: str = "b2"
    AGENT_EP_EXFIL: str = "c4"

    AGENT_WS_AGENT_SUFFIX: str = "/s/i"
    AGENT_WS_OPERATOR_SUFFIX: str = "/s/o"

    AGENT_HEARTBEAT_TIMEOUT: int = 15

    AGENT_TRANSPORT_ENC: bool = True
    AGENT_TRANSPORT_KEY_B64: str = ""
    # 与 AGENT_TRANSPORT_ENC 配套：为 True 时须能解析出 32 字节传输密钥（配置或 Mongo 自动生成），否则 Agent HTTP/WS 会 503
    AGENT_REQUIRE_AUTH_SIG: bool = True
    AGENT_AUTH_MAX_SKEW_SEC: int = 300

    ADMIN_WS_SECRET: str = ""

    OPERATOR_PROXY_HOST: str = "127.0.0.1"

    # 必选：相对 backend 目录；镜像内默认同路径
    GEOIP_COUNTRY_MMDB: str = "data/geoip/GeoLite2-City.mmdb"

    # 相对 backend 根目录（容器内 /app）；一键部署随镜像/ dist 携带 data/keys/extension.pem
    EXTENSION_CRX_PRIVATE_KEY_PATH: str = "data/keys/extension.pem"

    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720
    # 控制台 JWT 签名密钥（十六进制字符串，64 字符 = 32 字节熵）；留空则启动时在 MongoDB runtime_settings 自动生成并持久化随机密钥
    JWT_SECRET_KEY: str = ""

    # 应用日志级别（容器内 docker logs）：DEBUG / INFO / WARNING …
    WEBSTRIKE_LOG_LEVEL: str = "INFO"


settings = Settings()
