"""多租户架构 - SaaS 隔离与计费"""
import time
import hashlib
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from enum import Enum


class TenantStatus(Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    TRIAL = "trial"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class PlanType(Enum):
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"
    CUSTOM = "custom"


@dataclass
class PlanConfig:
    """套餐配置"""
    plan_type: PlanType
    name: str
    price_monthly: float
    price_yearly: float
    quota: Dict[str, int]  # 各类配额
    features: List[str]
    support_level: str = "community"
    sla_uptime: float = 99.0
    rate_limit_rpm: int = 60
    max_models: int = 5
    max_api_keys: int = 3
    max_webhooks: int = 1
    custom_domain: bool = False
    white_label: bool = False
    priority_support: bool = False
    dedicated_instance: bool = False


# 预设套餐
PLANS: Dict[PlanType, PlanConfig] = {
    PlanType.FREE: PlanConfig(
        plan_type=PlanType.FREE,
        name="免费版",
        price_monthly=0,
        price_yearly=0,
        quota={"daily_requests": 1000, "monthly_tokens": 100000, "storage_mb": 100},
        features=["基础模型访问", "API 接入", "社区支持"],
        support_level="community",
        sla_uptime=99.0,
        rate_limit_rpm=30,
        max_models=3,
        max_api_keys=1,
        max_webhooks=0
    ),
    PlanType.PRO: PlanConfig(
        plan_type=PlanType.PRO,
        name="专业版",
        price_monthly=29.99,
        price_yearly=299.99,
        quota={"daily_requests": 10000, "monthly_tokens": 1000000, "storage_mb": 1024},
        features=["全部模型访问", "优先级队列", "Webhook 支持", "邮件支持"],
        support_level="email",
        sla_uptime=99.5,
        rate_limit_rpm=300,
        max_models=10,
        max_api_keys=5,
        max_webhooks=5
    ),
    PlanType.ENTERPRISE: PlanConfig(
        plan_type=PlanType.ENTERPRISE,
        name="企业版",
        price_monthly=199.99,
        price_yearly=1999.99,
        quota={"daily_requests": 100000, "monthly_tokens": 10000000, "storage_mb": 10240},
        features=["全部模型访问", "最高优先级队列", "Webhook", "自定义域名", "白标", "专属支持"],
        support_level="priority",
        sla_uptime=99.9,
        rate_limit_rpm=1000,
        max_models=50,
        max_api_keys=20,
        max_webhooks=20,
        custom_domain=True,
        white_label=True,
        priority_support=True
    ),
    PlanType.CUSTOM: PlanConfig(
        plan_type=PlanType.CUSTOM,
        name="定制版",
        price_monthly=0,
        price_yearly=0,
        quota={"daily_requests": 999999, "monthly_tokens": 99999999, "storage_mb": 102400},
        features=["按需定制", "专属实例", "SLA 99.99%", "24/7 支持"],
        support_level="dedicated",
        sla_uptime=99.99,
        rate_limit_rpm=9999,
        max_models=999,
        max_api_keys=999,
        max_webhooks=999,
        custom_domain=True,
        white_label=True,
        priority_support=True,
        dedicated_instance=True
    )
}


@dataclass
class Tenant:
    """租户"""
    tenant_id: str
    name: str
    email: str
    plan: PlanType = PlanType.FREE
    status: TenantStatus = TenantStatus.ACTIVE
    created_at: float = field(default_factory=time.time)
    trial_ends_at: Optional[float] = None
    subscription_ends_at: Optional[float] = None

    # 使用统计
    daily_requests: int = 0
    monthly_tokens: int = 0
    usage_reset_at: float = field(default_factory=time.time)

    # 配置
    db_schema: str = ""
    storage_path: str = ""
    custom_domain: str = ""
    webhook_urls: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.db_schema:
            self.db_schema = f"tenant_{self.tenant_id}"
        if not self.storage_path:
            self.storage_path = f"/data/tenants/{self.tenant_id}"


class TenantManager:
    """租户管理器"""

    def __init__(self):
        self.tenants: Dict[str, Tenant] = {}
        self._lock = __import__("asyncio").Lock() if "asyncio" in dir() else None

    def create_tenant(
        self,
        name: str,
        email: str,
        plan: PlanType = PlanType.FREE,
        trial_days: int = 14,
        metadata: Dict[str, Any] = None
    ) -> Tenant:
        """创建租户"""
        tenant_id = f"th_{hashlib.sha256(f'{name}{email}{time.time()}'.encode()).hexdigest()[:12]}"

        tenant = Tenant(
            tenant_id=tenant_id,
            name=name,
            email=email,
            plan=plan,
            status=TenantStatus.TRIAL if trial_days > 0 else TenantStatus.ACTIVE,
            trial_ends_at=time.time() + trial_days * 86400 if trial_days > 0 else None,
            metadata=metadata or {}
        )

        self.tenants[tenant_id] = tenant
        return tenant

    def get_tenant(self, tenant_id: str) -> Optional[Tenant]:
        return self.tenants.get(tenant_id)

    def list_tenants(self, status: TenantStatus = None) -> List[Tenant]:
        tenants = list(self.tenants.values())
        if status:
            tenants = [t for t in tenants if t.status == status]
        return tenants

    def update_plan(self, tenant_id: str, plan: PlanType,
                    subscription_days: int = 30) -> bool:
        tenant = self.tenants.get(tenant_id)
        if not tenant:
            return False

        tenant.plan = plan
        tenant.subscription_ends_at = time.time() + subscription_days * 86400
        tenant.status = TenantStatus.ACTIVE
        return True

    def suspend_tenant(self, tenant_id: str) -> bool:
        tenant = self.tenants.get(tenant_id)
        if not tenant:
            return False
        tenant.status = TenantStatus.SUSPENDED
        return True

    def reactivate_tenant(self, tenant_id: str) -> bool:
        tenant = self.tenants.get(tenant_id)
        if not tenant:
            return False
        tenant.status = TenantStatus.ACTIVE
        return True

    def cancel_tenant(self, tenant_id: str) -> bool:
        tenant = self.tenants.get(tenant_id)
        if not tenant:
            return False
        tenant.status = TenantStatus.CANCELLED
        return True

    def delete_tenant(self, tenant_id: str) -> bool:
        return self.tenants.pop(tenant_id, None) is not None

    def check_quota(self, tenant_id: str, resource: str) -> Dict[str, Any]:
        """检查配额"""
        tenant = self.tenants.get(tenant_id)
        if not tenant:
            return {"allowed": False, "reason": "Tenant not found"}

        if tenant.status != TenantStatus.ACTIVE and tenant.status != TenantStatus.TRIAL:
            return {"allowed": False, "reason": f"Tenant is {tenant.status.value}"}

        # 试用期检查
        if tenant.trial_ends_at and time.time() > tenant.trial_ends_at:
            tenant.status = TenantStatus.EXPIRED
            return {"allowed": False, "reason": "Trial expired"}

        plan_config = PLANS[tenant.plan]
        quota_limit = plan_config.quota.get(resource)

        if quota_limit is None:
            return {"allowed": True, "limit": "unlimited"}

        current_usage = getattr(tenant, resource, 0)
        allowed = current_usage < quota_limit

        return {
            "allowed": allowed,
            "limit": quota_limit,
            "used": current_usage,
            "remaining": max(0, quota_limit - current_usage),
            "reset_at": tenant.usage_reset_at
        }

    def track_usage(self, tenant_id: str, resource: str, amount: int = 1):
        """追踪使用量"""
        tenant = self.tenants.get(tenant_id)
        if not tenant:
            return

        current = getattr(tenant, resource, 0)
        setattr(tenant, resource, current + amount)

        # 自动重置
        if time.time() > tenant.usage_reset_at:
            self._reset_usage(tenant)

    def _reset_usage(self, tenant: Tenant):
        """重置使用量（每月）"""
        tenant.daily_requests = 0
        tenant.monthly_tokens = 0
        tenant.usage_reset_at = time.time() + 30 * 86400

    def get_tenant_stats(self, tenant_id: str) -> Optional[Dict[str, Any]]:
        """获取租户统计"""
        tenant = self.tenants.get(tenant_id)
        if not tenant:
            return None

        plan = PLANS[tenant.plan]

        return {
            "tenant_id": tenant.tenant_id,
            "name": tenant.name,
            "plan": plan.name,
            "status": tenant.status.value,
            "created_at": tenant.created_at,
            "trial_ends_at": tenant.trial_ends_at,
            "subscription_ends_at": tenant.subscription_ends_at,
            "usage": {
                "daily_requests": {
                    "used": tenant.daily_requests,
                    "limit": plan.quota.get("daily_requests", "unlimited"),
                    "usage_pct": (
                        round(tenant.daily_requests / plan.quota["daily_requests"] * 100, 1)
                        if plan.quota.get("daily_requests") else 0
                    )
                },
                "monthly_tokens": {
                    "used": tenant.monthly_tokens,
                    "limit": plan.quota.get("monthly_tokens", "unlimited"),
                    "usage_pct": round(
                        tenant.monthly_tokens / plan.quota["monthly_tokens"] * 100, 1
                    ) if plan.quota.get("monthly_tokens") else 0
                }
            },
            "features": plan.features,
            "support_level": plan.support_level,
            "sla_uptime": plan.sla_uptime
        }

    def get_all_stats(self) -> Dict[str, Any]:
        """全局统计"""
        total = len(self.tenants)
        by_plan = {}
        by_status = {}

        for tenant in self.tenants.values():
            plan_name = PLANS[tenant.plan].name
            by_plan[plan_name] = by_plan.get(plan_name, 0) + 1
            by_status[tenant.status.value] = by_status.get(tenant.status.value, 0) + 1

        return {
            "total_tenants": total,
            "by_plan": by_plan,
            "by_status": by_status,
            "active_tenants": by_status.get("active", 0) + by_status.get("trial", 0)
        }


class BillingManager:
    """计费管理器"""

    def __init__(self, tenant_manager: TenantManager):
        self.tenant_manager = tenant_manager
        self.transactions: List[Dict[str, Any]] = []
        self.invoices: List[Dict[str, Any]] = []

    def calculate_price(
        self,
        plan: PlanType,
        billing_cycle: str = "monthly",
        discount_code: str = ""
    ) -> Dict[str, Any]:
        """计算价格"""
        plan_config = PLANS[plan]
        base_price = (
            plan_config.price_monthly if billing_cycle == "monthly"
            else plan_config.price_yearly
        )

        discount = 0.0
        discount_desc = ""

        # 年付优惠
        if billing_cycle == "yearly":
            discount += 0.17
            discount_desc = "年付优惠 (17%)"

        # 折扣码
        if discount_code:
            if discount_code == "LAUNCH50":
                discount += 0.50
                discount_desc += " + 首发五折"
            elif discount_code == "OPENSOURCE":
                discount += 0.30
                discount_desc += " + 开源贡献优惠 (30%)"

        final_price = round(base_price * (1 - min(discount, 0.90)), 2)

        return {
            "plan": plan_config.name,
            "billing_cycle": billing_cycle,
            "base_price": base_price,
            "discount": f"{discount * 100:.0f}%",
            "discount_description": discount_desc.strip(" +"),
            "final_price": final_price,
            "features": plan_config.features,
            "quota": plan_config.quota
        }

    def create_invoice(
        self,
        tenant_id: str,
        amount: float,
        description: str,
        billing_period: str
    ) -> Dict[str, Any]:
        """创建账单"""
        invoice = {
            "invoice_id": f"inv_{int(time.time())}_{hashlib.md5(tenant_id.encode()).hexdigest()[:6]}",
            "tenant_id": tenant_id,
            "amount": amount,
            "description": description,
            "billing_period": billing_period,
            "created_at": time.time(),
            "due_at": time.time() + 7 * 86400,
            "status": "pending",
            "paid_at": None,
            "payment_method": None
        }
        self.invoices.append(invoice)
        return invoice

    def record_payment(
        self,
        tenant_id: str,
        invoice_id: str,
        amount: float,
        payment_method: str = "alipay"
    ) -> bool:
        """记录支付"""
        for invoice in self.invoices:
            if invoice["invoice_id"] == invoice_id and invoice["tenant_id"] == tenant_id:
                invoice["status"] = "paid"
                invoice["paid_at"] = time.time()
                invoice["payment_method"] = payment_method

                transaction = {
                    "transaction_id": f"txn_{int(time.time())}_{hashlib.md5(str(amount).encode()).hexdigest()[:6]}",
                    "invoice_id": invoice_id,
                    "tenant_id": tenant_id,
                    "amount": amount,
                    "payment_method": payment_method,
                    "timestamp": time.time(),
                    "status": "completed"
                }
                self.transactions.append(transaction)
                return True
        return False

    def get_billing_history(self, tenant_id: str) -> Dict[str, Any]:
        """获取账单历史"""
        tenant_invoices = [i for i in self.invoices if i["tenant_id"] == tenant_id]
        total_paid = sum(i["amount"] for i in tenant_invoices if i["status"] == "paid")
        pending = sum(i["amount"] for i in tenant_invoices if i["status"] == "pending")

        return {
            "tenant_id": tenant_id,
            "total_invoices": len(tenant_invoices),
            "total_paid": round(total_paid, 2),
            "total_pending": round(pending, 2),
            "invoices": tenant_invoices
        }


tenant_manager = TenantManager()
billing_manager = BillingManager(tenant_manager)
