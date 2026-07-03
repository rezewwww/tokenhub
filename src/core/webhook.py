"""Webhook 系统 - 事件驱动的外部集成"""
import time
import json
import hashlib
import hmac
import asyncio
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum


class WebhookEvent(Enum):
    """Webhook 事件类型"""
    # 用户事件
    USER_CREATED = "user.created"
    USER_UPDATED = "user.updated"
    USER_DELETED = "user.deleted"
    USER_LOGIN = "user.login"
    USER_LOGOUT = "user.logout"

    # 订单事件
    ORDER_CREATED = "order.created"
    ORDER_PAID = "order.paid"
    ORDER_REFUNDED = "order.refunded"
    ORDER_CANCELLED = "order.cancelled"

    # 对话事件
    CHAT_STARTED = "chat.started"
    CHAT_COMPLETED = "chat.completed"
    CHAT_FAILED = "chat.failed"
    CHAT_STREAMING = "chat.streaming"

    # 系统事件
    SYSTEM_ERROR = "system.error"
    SYSTEM_WARNING = "system.warning"
    RATE_LIMIT_EXCEEDED = "system.rate_limit_exceeded"
    API_KEY_GENERATED = "api.key_generated"
    API_KEY_REVOKED = "api.key_revoked"

    # 计费事件
    BILLING_USAGE = "billing.usage"
    BILLING_INVOICE = "billing.invoice"
    BILLING_PAYMENT = "billing.payment"


@dataclass
class WebhookConfig:
    """Webhook 配置"""
    id: str
    url: str
    events: List[WebhookEvent]
    secret: str = ""
    active: bool = True
    description: str = ""
    retry_count: int = 3
    retry_delay: float = 5.0
    timeout: float = 10.0
    headers: Dict[str, str] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    last_triggered: Optional[float] = None
    success_count: int = 0
    failure_count: int = 0


@dataclass
class WebhookPayload:
    """Webhook 负载"""
    event: WebhookEvent
    data: Dict[str, Any]
    timestamp: float = field(default_factory=time.time)
    id: str = ""

    def __post_init__(self):
        if not self.id:
            raw = f"{self.event.value}{self.timestamp}{json.dumps(self.data, sort_keys=True)}"
            self.id = f"evt_{hashlib.sha256(raw.encode()).hexdigest()[:16]}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "event": self.event.value,
            "timestamp": self.timestamp,
            "data": self.data
        }


class EventBus:
    """事件总线"""

    def __init__(self):
        self._subscribers: Dict[WebhookEvent, List[Callable]] = {
            event: [] for event in WebhookEvent
        }
        self._async_subscribers: Dict[WebhookEvent, List[Callable]] = {
            event: [] for event in WebhookEvent
        }
        self.event_history: List[WebhookPayload] = []
        self.max_history = 5000

    def subscribe(self, event: WebhookEvent, handler: Callable):
        """同步订阅"""
        self._subscribers[event].append(handler)

    def subscribe_async(self, event: WebhookEvent, handler: Callable):
        """异步订阅"""
        self._async_subscribers[event].append(handler)

    def publish(self, event: WebhookEvent, data: Dict[str, Any]) -> WebhookPayload:
        """发布事件"""
        payload = WebhookPayload(event=event, data=data)

        self.event_history.append(payload)
        if len(self.event_history) > self.max_history:
            self.event_history = self.event_history[-self.max_history:]

        # 同步处理
        for handler in self._subscribers[event]:
            try:
                handler(payload)
            except Exception as e:
                print(f"Event handler error for {event.value}: {e}")

        # 异步处理
        for handler in self._async_subscribers[event]:
            try:
                asyncio.create_task(self._async_dispatch(handler, payload))
            except Exception as e:
                print(f"Async handler error for {event.value}: {e}")

        return payload

    async def publish_async(self, event: WebhookEvent,
                            data: Dict[str, Any]) -> WebhookPayload:
        """异步发布事件"""
        payload = WebhookPayload(event=event, data=data)

        for handler in self._subscribers[event]:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(payload)
                else:
                    handler(payload)
            except Exception as e:
                print(f"Event handler error: {e}")

        for handler in self._async_subscribers[event]:
            try:
                await handler(payload)
            except Exception as e:
                print(f"Async handler error: {e}")

        return payload

    async def _async_dispatch(self, handler: Callable, payload: WebhookPayload):
        """异步分发"""
        try:
            if asyncio.iscoroutinefunction(handler):
                await handler(payload)
            else:
                handler(payload)
        except Exception as e:
            print(f"Async dispatch error: {e}")

    def get_history(self, event: WebhookEvent = None,
                    limit: int = 100) -> List[WebhookPayload]:
        """获取事件历史"""
        history = self.event_history
        if event:
            history = [p for p in history if p.event == event]
        return history[-limit:]


class WebhookManager:
    """Webhook 管理器"""

    def __init__(self, event_bus: EventBus):
        self.event_bus = event_bus
        self.webhooks: Dict[str, WebhookConfig] = {}
        self.delivery_log: List[Dict[str, Any]] = []
        self.max_log_size = 10000

    def register_webhook(self, config: WebhookConfig) -> str:
        """注册 Webhook"""
        self.webhooks[config.id] = config

        for event in config.events:
            self.event_bus.subscribe_async(event, self._create_delivery_handler(config.id))

        return config.id

    def unregister_webhook(self, webhook_id: str) -> bool:
        """注销 Webhook"""
        if webhook_id in self.webhooks:
            del self.webhooks[webhook_id]
            return True
        return False

    def _create_delivery_handler(self, webhook_id: str):
        """创建交付处理器"""
        async def handler(payload: WebhookPayload):
            await self._deliver(webhook_id, payload)
        return handler

    async def _deliver(self, webhook_id: str, payload: WebhookPayload):
        """投递 Webhook"""
        config = self.webhooks.get(webhook_id)
        if not config or not config.active:
            return

        if payload.event not in config.events:
            return

        delivery = {
            "webhook_id": webhook_id,
            "url": config.url,
            "payload_id": payload.id,
            "event": payload.event.value,
            "timestamp": time.time(),
            "success": False,
            "attempts": 0,
            "status_code": None,
            "response": None,
            "error": None
        }

        for attempt in range(config.retry_count):
            delivery["attempts"] += 1
            try:
                result = await self._send_request(config, payload, attempt)
                delivery["status_code"] = result["status_code"]
                delivery["response"] = result["body"]

                if 200 <= result["status_code"] < 300:
                    delivery["success"] = True
                    config.success_count += 1
                    config.last_triggered = time.time()
                    break
                else:
                    delivery["error"] = f"HTTP {result['status_code']}"

            except Exception as e:
                delivery["error"] = str(e)

            if attempt < config.retry_count - 1:
                await asyncio.sleep(config.retry_delay * (attempt + 1))

        if not delivery["success"]:
            config.failure_count += 1

        self.delivery_log.append(delivery)
        if len(self.delivery_log) > self.max_log_size:
            self.delivery_log = self.delivery_log[-self.max_log_size:]

    async def _send_request(self, config: WebhookConfig,
                            payload: WebhookPayload,
                            attempt: int) -> Dict[str, Any]:
        """发送 HTTP 请求（模拟）"""
        # 生成签名
        body = json.dumps(payload.to_dict(), ensure_ascii=False)
        signature = hmac.new(
            config.secret.encode(),
            body.encode(),
            hashlib.sha256
        ).hexdigest()

        headers = {
            "Content-Type": "application/json",
            "User-Agent": "TokenHub-Webhook/1.0",
            "X-Webhook-ID": config.id,
            "X-Webhook-Event": payload.event.value,
            "X-Webhook-Signature": f"sha256={signature}",
            "X-Webhook-Attempt": str(attempt + 1),
            "X-Webhook-Delivery": payload.id,
            **config.headers
        }

        # 实际实现中应使用 aiohttp 进行 HTTP 请求
        # 这里模拟结果
        await asyncio.sleep(0.05)  # 模拟网络延迟

        return {
            "status_code": 200,
            "body": '{"received": true}',
            "headers": headers
        }

    def get_webhook_stats(self, webhook_id: str) -> Optional[Dict[str, Any]]:
        """获取 Webhook 统计"""
        config = self.webhooks.get(webhook_id)
        if not config:
            return None

        recent_deliveries = [
            d for d in self.delivery_log
            if d["webhook_id"] == webhook_id
        ][-100:]

        recent_success = sum(1 for d in recent_deliveries if d["success"])
        avg_attempts = (
            sum(d["attempts"] for d in recent_deliveries) / len(recent_deliveries)
            if recent_deliveries else 0
        )

        return {
            "webhook_id": webhook_id,
            "url": config.url,
            "events": [e.value for e in config.events],
            "active": config.active,
            "created_at": config.created_at,
            "last_triggered": config.last_triggered,
            "total_success": config.success_count,
            "total_failure": config.failure_count,
            "success_rate": (
                config.success_count / (config.success_count + config.failure_count) * 100
                if (config.success_count + config.failure_count) > 0 else 0
            ),
            "recent_success_rate": (
                recent_success / len(recent_deliveries) * 100
                if recent_deliveries else 0
            ),
            "avg_attempts": round(avg_attempts, 2)
        }

    def test_webhook(self, webhook_id: str) -> Dict[str, Any]:
        """测试 Webhook"""
        config = self.webhooks.get(webhook_id)
        if not config:
            return {"error": "Webhook not found"}

        test_payload = WebhookPayload(
            event=WebhookEvent.SYSTEM_WARNING,
            data={"type": "test", "message": "This is a test webhook"}
        )

        asyncio.create_task(self._deliver(webhook_id, test_payload))

        return {
            "status": "queued",
            "webhook_id": webhook_id,
            "test_payload_id": test_payload.id
        }

    def list_deliveries(self, webhook_id: str = None,
                        limit: int = 50) -> List[Dict[str, Any]]:
        """列出投递记录"""
        deliveries = self.delivery_log
        if webhook_id:
            deliveries = [d for d in deliveries if d["webhook_id"] == webhook_id]
        return deliveries[-limit:]


event_bus = EventBus()
webhook_manager = WebhookManager(event_bus)
