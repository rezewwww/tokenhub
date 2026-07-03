"""智能路由和负载均衡"""
import time
import random
import hashlib
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum
import asyncio
import aiohttp

from config.settings import settings


class LoadBalanceStrategy(Enum):
    """负载均衡策略"""
    ROUND_ROBIN = "round_robin"       # 轮询
    WEIGHTED_ROUND_ROBIN = "weighted" # 加权轮询
    LEAST_CONNECTIONS = "least_conn"  # 最少连接
    IP_HASH = "ip_hash"               # IP哈希
    RANDOM = "random"                 # 随机
    LEAST_RESPONSE_TIME = "least_rt" # 最短响应时间
    AI_OPTIMAL = "ai_optimal"         # AI智能路由


@dataclass
class UpstreamServer:
    """上游服务器"""
    id: str
    url: str
    weight: int = 1
    max_connections: int = 100
    timeout: int = 30
    health_check_url: Optional[str] = None
    
    # 运行时状态
    current_connections: int = 0
    total_requests: int = 0
    failed_requests: int = 0
    avg_response_time: float = 0.0
    last_health_check: float = 0
    is_healthy: bool = True
    
    @property
    def failure_rate(self) -> float:
        """失败率"""
        if self.total_requests == 0:
            return 0.0
        return self.failed_requests / self.total_requests
    
    @property
    def success_rate(self) -> float:
        """成功率"""
        return 1.0 - self.failure_rate


class UpstreamPool:
    """上游服务器池"""
    
    def __init__(self, strategy: LoadBalanceStrategy = LoadBalanceStrategy.ROUND_ROBIN):
        self.servers: Dict[str, UpstreamServer] = {}
        self.strategy = strategy
        self.current_index = 0
        self._lock = asyncio.Lock()
    
    def add_server(self, server: UpstreamServer):
        """添加服务器"""
        self.servers[server.id] = server
    
    def remove_server(self, server_id: str):
        """移除服务器"""
        if server_id in self.servers:
            del self.servers[server_id]
    
    async def get_server(self, request_context: Optional[Dict[str, Any]] = None) -> Optional[UpstreamServer]:
        """根据策略获取服务器"""
        if not self.servers:
            return None
        
        healthy_servers = [s for s in self.servers.values() if s.is_healthy]
        if not healthy_servers:
            return None
        
        async with self._lock:
            if self.strategy == LoadBalanceStrategy.ROUND_ROBIN:
                return self._round_robin(healthy_servers)
            elif self.strategy == LoadBalanceStrategy.WEIGHTED_ROUND_ROBIN:
                return self._weighted_round_robin(healthy_servers)
            elif self.strategy == LoadBalanceStrategy.LEAST_CONNECTIONS:
                return self._least_connections(healthy_servers)
            elif self.strategy == LoadBalanceStrategy.IP_HASH:
                return self._ip_hash(healthy_servers, request_context)
            elif self.strategy == LoadBalanceStrategy.RANDOM:
                return self._random(healthy_servers)
            elif self.strategy == LoadBalanceStrategy.LEAST_RESPONSE_TIME:
                return self._least_response_time(healthy_servers)
            elif self.strategy == LoadBalanceStrategy.AI_OPTIMAL:
                return self._ai_optimal(healthy_servers, request_context)
            else:
                return healthy_servers[0]
    
    def _round_robin(self, servers: List[UpstreamServer]) -> UpstreamServer:
        """轮询策略"""
        server = servers[self.current_index % len(servers)]
        self.current_index += 1
        return server
    
    def _weighted_round_robin(self, servers: List[UpstreamServer]) -> UpstreamServer:
        """加权轮询策略"""
        total_weight = sum(s.weight for s in servers)
        rand = random.randint(1, total_weight)
        
        cumulative = 0
        for server in servers:
            cumulative += server.weight
            if rand <= cumulative:
                return server
        return servers[-1]
    
    def _least_connections(self, servers: List[UpstreamServer]) -> UpstreamServer:
        """最少连接策略"""
        return min(servers, key=lambda s: s.current_connections)
    
    def _ip_hash(self, servers: List[UpstreamServer], context: Optional[Dict[str, Any]]) -> UpstreamServer:
        """IP哈希策略"""
        if not context or 'client_ip' not in context:
            return servers[0]
        
        ip = context['client_ip']
        hash_value = int(hashlib.md5(ip.encode()).hexdigest(), 16)
        return servers[hash_value % len(servers)]
    
    def _random(self, servers: List[UpstreamServer]) -> UpstreamServer:
        """随机策略"""
        return random.choice(servers)
    
    def _least_response_time(self, servers: List[UpstreamServer]) -> UpstreamServer:
        """最短响应时间策略"""
        return min(servers, key=lambda s: s.avg_response_time)
    
    def _ai_optimal(self, servers: List[UpstreamServer], context: Optional[Dict[str, Any]]) -> UpstreamServer:
        """AI智能路由策略"""
        if not context:
            return servers[0]
        
        # 根据请求特征选择最优服务器
        model = context.get('model', '')
        
        # 模型特定的路由规则
        model_preferences = {
            'gpt-4': [s for s in servers if 'high' in s.id.lower() or 'premium' in s.id.lower()],
            'gpt-3.5': [s for s in servers if 'fast' in s.id.lower() or 'standard' in s.id.lower()],
            'claude': [s for s in servers if 'claude' in s.id.lower()],
        }
        
        for model_pattern, preferred_servers in model_preferences.items():
            if model_pattern in model:
                available = [s for s in preferred_servers if s.is_healthy]
                if available:
                    return min(available, key=lambda s: s.avg_response_time)
        
        # 默认使用响应时间最短的
        return min(servers, key=lambda s: (s.avg_response_time, -s.success_rate))
    
    async def health_check(self, timeout: int = 5):
        """健康检查"""
        for server in self.servers.values():
            if not server.health_check_url:
                continue
            
            try:
                async with aiohttp.ClientSession() as session:
                    start_time = time.time()
                    async with session.get(
                        server.health_check_url,
                        timeout=aiohttp.ClientTimeout(total=timeout)
                    ) as response:
                        duration = time.time() - start_time
                        
                        server.is_healthy = response.status == 200
                        server.last_health_check = time.time()
                        
                        # 更新平均响应时间
                        if server.avg_response_time == 0:
                            server.avg_response_time = duration
                        else:
                            server.avg_response_time = 0.9 * server.avg_response_time + 0.1 * duration
                        
            except Exception:
                server.is_healthy = False
                server.failed_requests += 1
                server.last_health_check = time.time()
    
    def update_server_stats(self, server_id: str, success: bool, response_time: float):
        """更新服务器统计"""
        if server_id in self.servers:
            server = self.servers[server_id]
            server.current_connections = max(0, server.current_connections - 1)
            server.total_requests += 1
            
            if not success:
                server.failed_requests += 1
            
            # 更新平均响应时间
            if server.avg_response_time == 0:
                server.avg_response_time = response_time
            else:
                server.avg_response_time = 0.9 * server.avg_response_time + 0.1 * response_time
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "strategy": self.strategy.value,
            "total_servers": len(self.servers),
            "healthy_servers": sum(1 for s in self.servers.values() if s.is_healthy),
            "servers": [
                {
                    "id": s.id,
                    "url": s.url,
                    "is_healthy": s.is_healthy,
                    "current_connections": s.current_connections,
                    "total_requests": s.total_requests,
                    "success_rate": round(s.success_rate * 100, 2),
                    "avg_response_time": round(s.avg_response_time * 1000, 2)
                }
                for s in self.servers.values()
            ]
        }


class SmartRouter:
    """智能路由器"""
    
    def __init__(self):
        self.upstream_pools: Dict[str, UpstreamPool] = {}
        self.model_routing_rules: Dict[str, str] = {}
        self.fallback_servers: List[str] = []
        self._initialize_default_pools()
    
    def _initialize_default_pools(self):
        """初始化默认连接池"""
        # OpenAI 兼容 API 池
        openai_pool = UpstreamPool(LoadBalanceStrategy.AI_OPTIMAL)
        if settings.OPENAI_BASE_URL:
            openai_pool.add_server(UpstreamServer(
                id="openai-primary",
                url=settings.OPENAI_BASE_URL,
                weight=10,
                health_check_url=f"{settings.OPENAI_BASE_URL}/v1/models"
            ))
        self.upstream_pools["openai"] = openai_pool
        
        # Anthropic API 池
        anthropic_pool = UpstreamPool(LoadBalanceStrategy.ROUND_ROBIN)
        self.upstream_pools["anthropic"] = anthropic_pool
        
        # 自定义 API 池
        custom_pool = UpstreamPool(LoadBalanceStrategy.WEIGHTED_ROUND_ROBIN)
        self.upstream_pools["custom"] = custom_pool
    
    def add_upstream(self, pool_name: str, server: UpstreamServer):
        """添加上游服务器"""
        if pool_name not in self.upstream_pools:
            self.upstream_pools[pool_name] = UpstreamPool()
        self.upstream_pools[pool_name].add_server(server)
    
    def set_model_routing(self, model_prefix: str, pool_name: str):
        """设置模型路由规则"""
        self.model_routing_rules[model_prefix] = pool_name
    
    def get_pool_for_model(self, model: str) -> str:
        """根据模型获取连接池"""
        # 精确匹配
        if model in self.model_routing_rules:
            return self.model_routing_rules[model]
        
        # 前缀匹配
        for prefix, pool_name in self.model_routing_rules.items():
            if model.startswith(prefix):
                return pool_name
        
        # 默认池
        return "openai"
    
    async def route_request(self, model: str, request_context: Dict[str, Any]) -> Optional[UpstreamServer]:
        """路由请求"""
        pool_name = self.get_pool_for_model(model)
        
        if pool_name not in self.upstream_pools:
            pool_name = "openai"
        
        pool = self.upstream_pools[pool_name]
        server = await pool.get_server(request_context)
        
        # 如果主服务器不可用，尝试备用服务器
        if not server and self.fallback_servers:
            for fallback_id in self.fallback_servers:
                for p in self.upstream_pools.values():
                    if fallback_id in p.servers and p.servers[fallback_id].is_healthy:
                        return p.servers[fallback_id]
        
        return server
    
    async def health_check_all(self):
        """检查所有连接池健康状态"""
        for pool in self.upstream_pools.values():
            await pool.health_check()
    
    def get_all_stats(self) -> Dict[str, Any]:
        """获取所有统计信息"""
        return {
            "pools": {
                name: pool.get_stats()
                for name, pool in self.upstream_pools.items()
            },
            "model_routing": self.model_routing_rules,
            "fallback_servers": self.fallback_servers
        }


# 全局路由器实例
smart_router = SmartRouter()
