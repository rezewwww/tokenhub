"""性能优化配置"""
import os
from typing import Dict, Any

# 缓存配置
CACHE_CONFIG = {
    "type": os.getenv("CACHE_TYPE", "memory"),  # memory, redis, memcached
    "redis_url": os.getenv("REDIS_URL", "redis://localhost:6379/0"),
    "default_timeout": int(os.getenv("CACHE_TIMEOUT", 300)),  # 5分钟
    "key_prefix": "tokenhub:",
}

# 连接池配置
CONNECTION_POOLS = {
    "database": {
        "max_connections": int(os.getenv("DB_MAX_CONNECTIONS", 20)),
        "pool_recycle": int(os.getenv("DB_POOL_RECYCLE", 3600)),
        "pool_timeout": int(os.getenv("DB_POOL_TIMEOUT", 30)),
    },
    "redis": {
        "max_connections": int(os.getenv("REDIS_MAX_CONNECTIONS", 50)),
        "decode_responses": True,
    },
}

# 异步任务配置
ASYNC_CONFIG = {
    "enabled": os.getenv("ASYNC_ENABLED", "false").lower() == "true",
    "broker_url": os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    "result_backend": os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
    "worker_concurrency": int(os.getenv("CELERY_WORKER_CONCURRENCY", 4)),
}

# 性能监控配置
MONITORING_CONFIG = {
    "enabled": os.getenv("MONITORING_ENABLED", "false").lower() == "true",
    "prometheus_port": int(os.getenv("PROMETHEUS_PORT", 9090)),
    "metrics_path": os.getenv("METRICS_PATH", "/metrics"),
    "collect_interval": int(os.getenv("COLLECT_INTERVAL", 30)),
}

# 查询优化配置
QUERY_OPTIMIZATION = {
    "statement_timeout": int(os.getenv("STATEMENT_TIMEOUT", 10000)),  # 10秒
    "idle_in_transaction_session_timeout": int(os.getenv("IDLE_TIMEOUT", 10000)),
    "enable_parallel_query": os.getenv("ENABLE_PARALLEL_QUERY", "true").lower() == "true",
}

# 压缩配置
COMPRESSION_CONFIG = {
    "enabled": os.getenv("COMPRESSION_ENABLED", "true").lower() == "true",
    "level": int(os.getenv("COMPRESSION_LEVEL", 6)),
    "min_size": int(os.getenv("COMPRESSION_MIN_SIZE", 500)),  # 字节
}

# 静态文件缓存
STATIC_CACHE_CONFIG = {
    "max_age": int(os.getenv("STATIC_CACHE_MAX_AGE", 86400)),  # 1天
    "immutable": os.getenv("STATIC_CACHE_IMMUTABLE", "true").lower() == "true",
}

# WebSocket 配置
WEBSOCKET_CONFIG = {
    "enabled": os.getenv("WEBSOCKET_ENABLED", "false").lower() == "true",
    "ping_interval": int(os.getenv("WEBSOCKET_PING_INTERVAL", 30)),
    "ping_timeout": int(os.getenv("WEBSOCKET_PING_TIMEOUT", 10)),
    "max_message_size": int(os.getenv("WEBSOCKET_MAX_SIZE", 16 * 1024 * 1024)),  # 16MB
}

# 批量操作配置
BATCH_OPERATION_CONFIG = {
    "max_batch_size": int(os.getenv("MAX_BATCH_SIZE", 100)),
    "batch_timeout": int(os.getenv("BATCH_TIMEOUT", 30)),
}

# 性能优化开关
OPTIMIZATION_FLAGS = {
    "query_caching": os.getenv("QUERY_CACHING", "true").lower() == "true",
    "response_caching": os.getenv("RESPONSE_CACHING", "true").lower() == "true",
    "connection_pooling": os.getenv("CONNECTION_POOLING", "true").lower() == "true",
    "lazy_loading": os.getenv("LAZY_LOADING", "true").lower() == "true",
    "compression": os.getenv("COMPRESSION", "true").lower() == "true",
}
