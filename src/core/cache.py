"""Redis 缓存和会话管理"""
import json
import hashlib
from typing import Any, Optional, Callable, List
from datetime import timedelta
from functools import wraps
import redis
from redis.asyncio import Redis as AsyncRedis
from redis.connection import ConnectionPool

from config.settings import settings
from config.performance import CACHE_CONFIG


class CacheManager:
    """缓存管理器"""
    
    def __init__(self, redis_url: str = None):
        self.redis_url = redis_url or CACHE_CONFIG.get("redis_url", "redis://localhost:6379/0")
        self.key_prefix = CACHE_CONFIG.get("key_prefix", "tokenhub:")
        
        # 同步 Redis
        self.sync_client = redis.from_url(
            self.redis_url,
            decode_responses=True,
            max_connections=CACHE_CONFIG.get("max_connections", 50)
        )
        
        # 异步 Redis
        self.async_client = AsyncRedis.from_url(
            self.redis_url,
            decode_responses=True,
            max_connections=CACHE_CONFIG.get("max_connections", 50)
        )
    
    def _make_key(self, key: str) -> str:
        """生成带前缀的键"""
        return f"{self.key_prefix}{key}"
    
    # ========== 基础操作 ==========
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        value = self.sync_client.get(self._make_key(key))
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value
        return None
    
    def set(self, key: str, value: Any, ttl: int = None) -> bool:
        """设置缓存"""
        ttl = ttl or CACHE_CONFIG.get("default_timeout", 300)
        serialized = json.dumps(value) if not isinstance(value, str) else value
        return self.sync_client.setex(self._make_key(key), ttl, serialized)
    
    def delete(self, key: str) -> int:
        """删除缓存"""
        return self.sync_client.delete(self._make_key(key))
    
    def exists(self, key: str) -> bool:
        """检查键是否存在"""
        return self.sync_client.exists(self._make_key(key)) > 0
    
    def expire(self, key: str, ttl: int) -> bool:
        """设置过期时间"""
        return self.sync_client.expire(self._make_key(key), ttl)
    
    def ttl(self, key: str) -> int:
        """获取剩余生存时间"""
        return self.sync_client.ttl(self._make_key(key))
    
    # ========== 异步操作 ==========
    
    async def async_get(self, key: str) -> Optional[Any]:
        """异步获取缓存"""
        value = await self.async_client.get(self._make_key(key))
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value
        return None
    
    async def async_set(self, key: str, value: Any, ttl: int = None) -> bool:
        """异步设置缓存"""
        ttl = ttl or CACHE_CONFIG.get("default_timeout", 300)
        serialized = json.dumps(value) if not isinstance(value, str) else value
        return await self.async_client.setex(self._make_key(key), ttl, serialized)
    
    async def async_delete(self, key: str) -> int:
        """异步删除缓存"""
        return await self.async_client.delete(self._make_key(key))
    
    # ========== 高级操作 ==========
    
    def get_many(self, keys: List[str]) -> dict:
        """批量获取"""
        if not keys:
            return {}
        
        full_keys = [self._make_key(k) for k in keys]
        values = self.sync_client.mget(full_keys)
        
        result = {}
        for key, = None) -> int:
        """批量设置"""
        ttl = ttl or CACHE_CONFIG.get("default_timeout", 300)
        pipe = self.sync_client.pipeline()
        
        for key, value in data.items():
            serialized = json.dumps(value) if not isinstance(value, str) else value
            pipe.setex(self._make_key(key), ttl, serialized)
        
        return len(pipe.execute())
    
    def delete_pattern(self, pattern: str) -> int:
        """删除匹配模式的所有键"""
        full_pattern = self._make_key(pattern)
        keys = list(self.sync_client.scan_iter(match=full_pattern))
        if keys:
            return self.sync_client.delete(*keys)
        return 0
    
    def increment(self, key: str, amount: int = 1) -> int:
        """递增"""
        return self.sync_client.incr(self._make_key(key), amount)
    
    def decrement(self, key: str, amount: int = 1) -> int:
        """递减"""
        return self.sync_client.decr(self._make_key(key), amount)
    
    # ========== 缓存装饰器 ==========
    
    def cached(self, ttl: int = None, key_func: Callable = None):
        """缓存装饰器"""
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                # 生成缓存键
                if key_func:
                    cache_key = key_func(*args, **kwargs)
                else:
                    key_parts = [func.__name__]
                    key_parts.extend(str(a) for a in args)
                    key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
                    cache_key = hashlib.md5(":".join(key_parts).encode()).hexdigest()
                
                # 尝试获取缓存
                cached_value = self.get(cache_key)
                if cached_value is not None:
                    return cached_value
                
                # 执行函数并缓存结果
                result = func(*args, **kwargs)
                if result is not None:
                    self.set(cache_key, result, ttl)
                return result
            
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                if key_func:
                    cache_key = key_func(*args, **kwargs)
                else:
                    key_parts = [func.__name__]
                    key_parts.extend(str(a) for a in args)
                    key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
                    cache_key = hashlib.md5(":".join(key_parts).encode()).hexdigest()
                
                cached_value = await self.async_get(cache_key)
                if cached_value is not None:
                    return cached_value
                
                result = await func(*args, **kwargs)
                if result is not None:
                    await self.async_set(cache_key, result, ttl)
                return result
            
            return async_wrapper if asyncio.iscoroutinefunction(func) else wrapper
        return decorator


class SessionManager:
    """会话管理器"""
    
    def __init__(self, cache_manager: CacheManager = None):
        self.cache = cache_manager or CacheManager()
        self.session_prefix = "session:"
        self.default_ttl = 86400 *        session_id = secrets.token_urlsafe(32)
        
        session_data = {
            "user_id": user_id,
            "created_at": __import__("time").time(),
            **(data or {})
        }
        
        self.cache.set(
            f"{self.session_prefix}{session_id}",
            session_data,
            ttl or self.default_ttl
        )
        
        return session_id
    
    def get_session(self self.get_session(session_id)
        if not session:
            return False
        
        session.update(data)
        remaining_ttl = self.cache.ttl(f"{self.session_prefix}{session_id}")
        return self.cache.set(
            f"{self.session_prefix}{session_id}",
            session,
            remaining_ttl or self.default_ttl
        )
    
    def delete_session(self, session_id: str) -> bool:
        """删除会话"""
        return self.cache.delete(f"{self.session_prefix}{session_id}") > 0
    
    def refresh_session(self, session_id: str, ttl: int = None) -> bool:
        """刷新会话"""
        return self.cache.expire(
            f"{self.session_prefix}{session_id}",
            ttl or self.default_ttl
        )
    
    def get_user_sessions(self, user_id: int) -> List[str]:
        """获取用户所有会话"""
        session_ids = []
        pattern = f"{self.cache.key_prefix}{self.session_prefix}*"
        
        for key in self.cache.sync_client.scan_iter(match=pattern):
            session_data = self.cache.get(key.replace(self.cache.key_prefix, ""))
            if session_data and session_data.get("user_id") == user_id:
                session_ids.append(key.replace(f"{self.cache.key_prefix}{self.session_prefix}", ""))
        
        return session_ids
    
    def delete_user_sessions(self, user_id: int) -> int:
        """删除用户所有会话"""
        count = 0
        for session_id in self.get_user_sessions(user_id):
            if self.delete_session(session_id):
                count += 1
        return count


class RateLimiter:
    """速率限制器"""
    
    def __init__(self, cache_manager: CacheManager = None):
        self.cache = cache_manager or CacheManager()
        self.limiter_prefix = "ratelimit:"
    
    def check_rate_limit(
        self,
        identifier: str,
        max_requests: int,
        window_seconds: int
    ) -> tuple[bool, dict]:
        """
        检查速率限制
        
        Args:
            identifier: 标识符（用户ID/IP/API Key等）
            max_requests: 最大请求数
            window_seconds: 时间窗口（秒）
        
        Returns:
            (是否允许, 限制信息)
        """
        key = f"{self.limiter_prefix}{identifier}"
        current = self.cache.get(key) or {"count": 0, "reset_at": 0}
        
        now = __import__("time").time()
        
        # 窗口已过期，重置
        if now >= current["reset_at"]:
            current = {
                "count": 1,
                "reset_at": now + window_seconds
            }
            self.cache.set(key, current, window_seconds)
            
            return True, {
                "allowed": True,
                "remaining": max_requests - 1,
                "reset_at": int(current["reset_at"]),
                "retry_after": None
            }
        
        # 窗口内请求数已满
        if current["count"] >= max_requests:
            return False, {
                "allowed": False,
                "remaining": 0,
                "reset_at": int(current["reset_at"]),
                "retry_after": int(current["reset_at"] - now)
            }
        
        # 增加计数
        current["count"] += 1
        self.cache.set(key, current, int(current["reset_at"] - now) + 1)
        
        return True, {
            "allowed": True,
            "remaining": max_requests - current["count"],
            "reset_at": int(current["reset_at"]),
            "retry_after": None
        }
    
    def sliding_window(
        self,
        identifier: str,
        max_requests: int,
        window_seconds: int
    ) -> tuple[bool, dict]:
        """
        滑动窗口速率限制
        
        相比固定窗口，更平滑地控制请求速率
        """
        key = f"{self.limiter_prefix}sw:{identifier}"
        now = __import__("time").time()
        window_start = now - window_seconds
        
        # 使用有序集合实现滑动窗口
        pipe = self.cache.sync_client.pipeline()
        
        # 移除过期请求
        pipe.zremrangebyscore(key, 0, window_start)
        
        # 获取当前请求数
        pipe.zcard(key)
        
        # 添加当前请求
        pipe.zadd(key, {str(now): now})
        
        # 设置过期
        pipe.expire(key, window_seconds)
        
        results = pipe.execute()
        current_count = results[1]
        
        if current_count >= max_requests:
            # 移除刚添加的请求
            self.cache.sync_client.zrem(key, str(now))
            oldest = self.cache.sync_client.zrange(key, 0, 0, withscores=True)
            retry_after = int(oldest[0][1] + window_seconds - now) if oldest else window_seconds
            
            return False, {
                "allowed": False,
                "remaining": 0,
                "retry_after": retry_after
            }
        
        return True, {
            "allowed": True,
            "remaining": max_requests - current_count - 1,
            "retry_after": None
        }
    
    def token_bucket(
        self,
        identifier: str,
        bucket_size: int,
        refill_rate: float  # 每秒补充的令牌数
    ) -> tuple[bool, dict]:
        """
        令牌桶算法
        
        允许突发请求，但长期速率受 refill_rate 限制
        """
        key = f"{self.limiter_prefix}tb:{identifier}"
        now = __import__("time").time()
        
        bucket_data = self.cache.get(key) or {
            "tokens": bucket_size,
            "last_refill": now
        }
        
        # 计算应该补充的令牌数
        elapsed = now - bucket_data["last_refill"]
        tokens_to_add = elapsed * refill_rate
        bucket_data["tokens"] = min(bucket_size, bucket_data["tokens"] + tokens_to_add)
        bucket_data["last_refill"] = now
        
        if bucket_data["tokens"] >= 1:
            bucket_data["tokens"] -= 1
            self.cache.set(key, bucket_data, 3600)
            
            return True, {
                "allowed": True,
                "remaining_tokens": int(bucket_data["tokens"])
            }
        
        self.cache.set(key, bucket_data, 3600)
        
        return False, {
            "allowed": False,
            "remaining_tokens": 0,
            "retry_after": int(1 / refill_rate)  # 等待一个令牌
        }


# 全局实例
import asyncio
cache_manager = CacheManager()
session_manager = SessionManager(cache_manager)
rate_limiter = RateLimiter(cache_manager)
