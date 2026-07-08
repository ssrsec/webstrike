"""
MongoDB 异步数据库连接（Motor）
"""
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from typing import Optional

from pymongo import ReturnDocument

from core.config import settings


class Database:
    """数据库连接管理器"""
    
    client: Optional[AsyncIOMotorClient] = None
    database: Optional[AsyncIOMotorDatabase] = None
    
    @classmethod
    async def connect(cls) -> None:
        """建立 MongoDB 连接"""
        cls.client = AsyncIOMotorClient(settings.MONGODB_URI)
        cls.database = cls.client[settings.MONGODB_DB_NAME]
        # 测试连接
        await cls.client.admin.command('ping')
        print(f"MongoDB 连接成功: {settings.MONGODB_URI}/{settings.MONGODB_DB_NAME}")
        await cls.ensure_indexes()
        await cls.migrate_missing_agent_seq()

    @classmethod
    async def next_agent_seq(cls) -> int:
        """全局自增序号（用于控制台展示，非安全 ID）。"""
        if cls.database is None:
            raise RuntimeError("数据库未连接")
        col = cls.database["counters"]
        doc = await col.find_one_and_update(
            {"_id": "agent_seq"},
            {"$inc": {"v": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return int(doc["v"])

    @classmethod
    async def migrate_missing_agent_seq(cls) -> None:
        """为历史无 seq 的文档补序号（启动时一次性扫描）。"""
        if cls.database is None:
            return
        agents = cls.database["agents"]
        try:
            async for doc in agents.find({"seq": {"$exists": False}}):
                seq = await cls.next_agent_seq()
                await agents.update_one({"_id": doc["_id"]}, {"$set": {"seq": seq}})
        except Exception as e:
            print(f"agent seq 回填提示: {e}")

    @classmethod
    async def ensure_indexes(cls) -> None:
        """列表分页与统计常用索引（幂等）。"""
        if cls.database is None:
            return
        agents = cls.database["agents"]
        blocks = cls.database["agent_blocks"]
        tasks = cls.database["tasks"]
        vault = cls.database["vault"]
        proxy_nodes = cls.database["proxy_nodes"]
        templates = cls.database["extension_templates"]
        audit_logs = cls.database["audit_logs"]
        console_users = cls.database["console_users"]
        console_site_settings = cls.database["console_site_settings"]
        runtime_settings = cls.database["runtime_settings"]
        counters = cls.database["counters"]
        system_configs = cls.database["system_configs"]
        try:
            await agents.create_index([("last_seen", -1)])
            await agents.create_index("agent_id")
            await agents.create_index("seq")
            await agents.create_index("remark")
            await agents.create_index("public_ip")

            await blocks.create_index("agent_id", unique=True)
            await blocks.create_index([("created_at", -1)])

            await tasks.create_index([("agent_id", 1), ("created_at", -1)])
            await tasks.create_index([("agent_id", 1), ("status", 1), ("created_at", -1)])
            await tasks.create_index("task_id", unique=True)

            await vault.create_index([("agent_id", 1), ("collected_at", -1)])
            await vault.create_index("task_id")

            await proxy_nodes.create_index([("created_at", -1)])
            await proxy_nodes.create_index([("agent_id", 1), ("listen_host", 1)])
            await proxy_nodes.create_index([("listen_host", 1), ("port", 1)], unique=True)
            await proxy_nodes.create_index("node_id", unique=True)

            await templates.create_index([("created_at", -1)])
            await templates.create_index("name")
            await templates.create_index("template_id", unique=True)

            await audit_logs.create_index([("created_at", -1)])
            await audit_logs.create_index("username")
            await audit_logs.create_index("action")
            await audit_logs.create_index("category")
            await audit_logs.create_index("client_ip")

            await console_users.create_index("username", unique=True)
            await console_site_settings.create_index("updated_at")

            decoy_page_templates = cls.database["decoy_page_templates"]
            await decoy_page_templates.create_index([("updated_at", -1)])
            await runtime_settings.create_index("updated_at")
            await counters.create_index("v")
            await system_configs.create_index("updated_at")

            operator_mitm_sessions = cls.database["operator_mitm_sessions"]
            await operator_mitm_sessions.create_index([("expire_at", 1)])
        except Exception as e:
            print(f"agents 索引创建提示: {e}")
    
    @classmethod
    async def disconnect(cls) -> None:
        """关闭 MongoDB 连接"""
        if cls.client:
            cls.client.close()
            print("MongoDB 连接已关闭")
    
    @classmethod
    def get_collection(cls, collection_name: str):
        """获取集合对象"""
        if cls.database is None:
            raise RuntimeError("数据库未连接，请先调用 Database.connect()")
        return cls.database[collection_name]


# 全局数据库实例
db = Database()
