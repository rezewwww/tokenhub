"""性能优化工具"""
import time
import functools
import hashlib
import json
from typing import Any, Callable, Dict, Optional, Union
from datetime import datetime, timedelta
import pickle

from config.performance import CACHE_CONFIG, OPTIMIZATION_FLAGS


class PerformanceTimer:
    """性能计时器"""
    
    def __init__(self, name: str = ""):
        self.name = name
        self.start_time = None
        self.end_time = None
    
    def __enter__(self):
        self.start_time = time.perf_counter()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end_time = time.perf_counter()
        if self.name:
            print(f"{self.name} 耗时: {self.elapsed:.4f}秒")
    
    @property
    def elapsed(self) -> float:
        """获取耗时"""
        if self.start_time is None:
            return 0.0
        end = self.end_time or time.perf_counter()
        return end - self.start_time


def timer_decorator(name: str = ""):
    """计时装饰器"""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            with PerformanceTimer(name or func.__name__):
                return func(*args, **kwargs)
        return wrapper
    return decorator


class QueryCache:
    """查询缓存"""
    
    def __init__(self):
        self.cache = {}
        self.hits = 0
        self.misses = 0
    
    def get_key(self, query: str, params: tuple) -> str:
        """生成缓存键"""
        key_data = f"{query}:{params}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def get(self, query: str, params: tuple) -> Optional[Any]:
        """获取缓存"""
        if not OPTIMIZATION_FLAGS["query_caching"]:
            return None
        
        key = self.get_key(query, params)
        if key in self.cache:
            self.hits += 1
            return self.cache[key]
        self.misses += 1
        return None
    
    def set(self, query: str, params: tuple, result: Any, ttl: int = 300):
        """设置缓存"""
        if not OPTIMIZATION_FLAGS["query_caching"]:
            return
        
        key = self.get_key(query, params)
        self.cache[key] = {
            "result": result,
            "expires": time.time() + ttl
        }
    
    def clear_expired(self):
        """清理过期缓存"""
        now = time.time()
        expired_keys = [
            key for key, value in self.cache.items()
            if value["expires"] < now
        ]
        for key in expired_keys:
            del self.cache[key]
    
    def stats(self) -> Dict[str, int]:
        """获取统计信息"""
        return {
            "size": len(self.cache),
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": self.hits / (self.hits + self.misses) if (self.hits + self.misses) > 0 else 0
        }


class ConnectionPool:
    """连接池管理"""
    
    def __init__(self, max_connections: int = 20):
        self.max_connections = max_connections
        self.connections = []
        self.in_use = set()
    
    def acquire(self):
        """获取连接"""
        # 简化实现，实际应使用真正的连接池如 SQLAlchemy 或 psycopg2.pool
        if len(self.in_use) >= self.max_connections:
            raise RuntimeError("连接池耗尽")
        
        # 这里返回模拟连接
        conn_id = len(self.in_use)
        self.in_use.add(conn_id)
        return conn_id
    
    def release(self, conn_id):
        """释放连接"""
        self.in_use.discard(conn_id)
    
    def stats(self) -> Dict[str, int]:
        """获取统计信息"""
        return {
            "total": self.max_connections,
            "in_use": len(self.in_use),
            "available": self.max_connections - len(self.in_use),
            "usage_rate": len(self.in_use) / self.max_connections
        }


class ResponseCompressor:
    """响应压缩"""
    
    def __init__(self, min_size: int = 500, level: int = 6):
        self.min_size = min_size
        self.level = level
    
    def compress(self, data: Union[str, bytes]) -> bytes:
        """压缩数据"""
        if isinstance(data, str):
            data = data.encode('utf-8')
        
        if len(data) < self.min_size:
            return data
        
        import gzip
        return gzip.compress(data, compresslevel=self.level)
    
    def decompress(self, data: bytes) -> bytes:
        """解压数据"""
        import gzip
        return gzip.decompress(data)


class BatchProcessor:
    """批量处理器"""
    
    def __init__(self, max_batch_size: int = 100, timeout: int = 30):
        self.max_batch_size = max_batch_size
        self.timeout = timeout
        self.batch = []
        self.last_flush = time.time()
    
    def add(self, item: Any):
        """添加项目到批量"""
        self.batch.append(item)
        
        # 检查是否需要刷新
        if len(self.batch) >= self.max_batch_size:
            self.flush()
        elif time.time() - self.last_flush >= self.timeout:
            self.flush()
    
    def flush(self):
        """刷新批量"""
        if not self.batch:
            return
        
        # 这里应该执行批量操作
        # 例如: db.session.bulk_save_objects(self.batch)
        print(f"批量处理 {len(self.batch)} 个项目")
        
        self.batch.clear()
        self.last_flush = time.time()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.flush()


class MetricsCollector:
    """指标收集器"""
    
    def __init__(self):
        self.metrics = {
            "requests": 0,
            "errors": 0,
            "response_time": [],
            "cache_hits": 0,
            "cache_misses": 0,
        }
    
    def record_request(self, duration: float):
        """记录请求"""
        self.metrics["requests"] += 1
        self.metrics["response_time"].append(duration)
        # 保持最近1000个响应时间
        if len(self.metrics["response_time"]) > 1000:
            self.metrics["response_time"] = self.metrics["response_time"][-1000:]
    
    def record_error(self):
        """记录错误"""
        self.metrics["errors"] += 1
    
    def record_cache_hit(self):
        """记录缓存命中"""
        self.metrics["cache_hits"] += 1
    
    def record_cache_miss(self):
        """记录缓存未命中"""
        self.metrics["cache_misses"] += 1
    
    def get_metrics(self) -> Dict[str, Any]:
        """获取指标"""
        response_times = self.metrics["response_time"]
        avg_response_time = sum(response_times) / len(response_times) if response_times else 0
        
        return {
            "requests_total": self.metrics["requests"],
            "errors_total": self.metrics["errors"],
            "error_rate": self.metrics["errors"] / self.metrics["requests"] if self.metrics["requests"] > 0 else 0,
            "avg_response_time": avg_response_time,
            "p95_response_time": sorted(response_times)[int(len(response_times) * 0.95)] if response_times else 0,
            "p99_response_time": sorted(response_times)[int(len(response_times) * 0.99)] if response_times else 0,
            "cache_hit_rate": self.metrics["cache_hits"] / (self.metrics["cache_hits"] + self.metrics["cache_misses"]) 
                            if (self.metrics["cache_hits"] + self.metrics["cache_misses"]) > 0 else 0,
        }


# 全局实例
query_cache = QueryCache()
connection_pool = ConnectionPool()
response_compressor = ResponseCompressor()
metrics_collector = MetricsCollector()
