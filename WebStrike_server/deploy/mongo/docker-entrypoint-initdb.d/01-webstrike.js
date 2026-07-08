// 仅在数据卷为空、Mongo 首次初始化时执行（官方 entrypoint 会调用本目录下脚本）
// 应用库名与 compose 中 MONGO_INITDB_DATABASE / 后端 MONGODB_DB_NAME 一致
db = db.getSiblingDB('webstrike');
// 后续可在此添加 createIndex 等，例如：
// db.some_collection.createIndex({ field: 1 }, { unique: true });
