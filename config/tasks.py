"""异步任务和队列配置"""
import os
from typing import Dict, Any

# Celery 配置
CELERY_CONFIG = {
    "broker_url": os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    "result_backend": os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
    "task_serializer": "json",
    "result_serializer": "json",
    "accept_content": ["json"],
    "timezone": "Asia/Shanghai",
    "enable_utc": True,
    "task_track_started": True,
    "task_time_limit": int(os.getenv("CELERY_TASK_TIME_LIMIT", 30 * 60)),  # 30分钟
    "task_soft_time_limit": int(os.getenv("CELERY_TASK_SOFT_TIME_LIMIT", 25 * 60)),
    "worker_max_tasks_per_child": int(os.getenv("CELERY_MAX_TASKS_PER_CHILD", 1000)),
    "worker_max_memory_per_child": int(os.getenv("CELERY_MAX_MEMORY_PER_CHILD", 200000)),  # 200MB
}

# 任务队列配置
TASK_QUEUES = {
    "default": {
        "exchange": "default",
        "exchange_type": "direct",
        "routing_key": "default",
    },
    "high_priority": {
        "exchange": "high_priority",
        "exchange_type": "direct",
        "routing_key": "high_priority",
    },
    "low_priority": {
        "exchange": "low_priority",
        "exchange_type": "direct",
        "routing_key": "low_priority",
    },
    "email": {
        "exchange": "email",
        "exchange_type": "direct",
        "routing_key": "email",
    },
    "webhook": {
        "exchange": "webhook",
        "exchange_type": "direct",
        "routing_key": "webhook",
    },
}

# 任务路由
TASK_ROUTES = {
    "src.tasks.email.*": {"queue": "email"},
    "src.tasks.webhook.*": {"queue": "webhook"},
    "src.tasks.ai.*": {"queue": "high_priority"},
    "src.tasks.cleanup.*": {"queue": "low_priority"},
}

# 定时任务配置
CELERY_BEAT_SCHEDULE = {
    "cleanup_expired_sessions": {
        "task": "src.tasks.cleanup.cleanup_expired_sessions",
        "schedule": 3600.0,  # 每小时
    },
    "update_exchange_rates": {
        "task": "src.tasks.currency.update_exchange_rates",
        "schedule": 86400.0,  # 每天
    },
    "send_daily_reports": {
        "task": "src.tasks.reports.send_daily_reports",
        "schedule": 86400.0,  # 每天 8:00
        "args": (8, 0),
    },
    "backup_database": {
        "task": "src.tasks.backup.backup_database",
        "schedule": 86400.0,  # 每天 2:00
        "args": (2, 0),
    },
}

# 任务重试配置
TASK_RETRY_CONFIG = {
    "max_retries": int(os.getenv("TASK_MAX_RETRIES", 3)),
    "retry_backoff": os.getenv("TASK_RETRY_BACKOFF", "true").lower() == "true",
    "retry_backoff_max": int(os.getenv("TASK_RETRY_BACKOFF_MAX", 600)),  # 10分钟
    "retry_jitter": os.getenv("TASK_RETRY_JITTER", "true").lower() == "true",
}

# 任务结果配置
TASK_RESULT_CONFIG = {
    "expires": int(os.getenv("TASK_RESULT_EXPIRES", 86400)),  # 1天
    "ignore_result": os.getenv("TASK_IGNORE_RESULT", "false").lower() == "true",
    "store_errors_even_if_ignored": True,
}

# 监控配置
TASK_MONITORING = {
    "enabled": os.getenv("TASK_MONITORING_ENABLED", "true").lower() == "true",
    "flower_port": int(os.getenv("FLOWER_PORT", 5555)),
    "flower_basic_auth": os.getenv("FLOWER_BASIC_AUTH", "").split(":") if os.getenv("FLOWER_BASIC_AUTH") else None,
}
