"""安全加固模块 - 速率限制、安全头、输入清洗、API密钥管理"""
import time
import hashlib
import secrets
import re
import html
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from functools import wraps
import asyncio


class RateLimitAlgorithm(Enum):
    FIXED_WINDOW = "fixed_window"
    SLIDING_WINDOW = "sliding_window"
    TOKEN_BUCKET = "token_bucket"
    LEAKY_BUCKET = "leaky_bucket"


@dataclass
class RateLimitRule:
    """频率限制规则"""
    max_requests: int
    window_seconds: int
    algorithm: RateLimitAlgorithm = RateLimitAlgorithm.SLIDING_WINDOW
    block_duration: int = 300  # 封禁秒数
    whitelist_ips: List[str] = field(default_factory=list)
    whitelist_paths: List[str] = field(default_factory=list)


class RateLimiter:
    """速率限制器"""

    def __init__(self):
        self.rules: Dict[str, RateLimitRule] = {}
        self._buckets: Dict[str, Dict[str, Any]] = {}
        self._blocked: Dict[str, float] = {}
        self._lock = asyncio.Lock()

    def add_rule(self, name: str, rule: RateLimitRule):
        self.rules[name] = rule

    async def check(self, key: str, rule_name: str) -> Tuple[bool, Dict[str, Any]]:
        rule = self.rules.get(rule_name)
        if not rule:
            return True, {}

        async with self._lock:
            # 检查封禁
            if key in self._blocked:
                if time.time() < self._blocked[key]:
                    remaining = int(self._blocked[key] - time.time())
                    return False, {
                        "blocked": True, "remaining_seconds": remaining,
                        "retry_after": remaining
                    }
                del self._blocked[key]

            bucket = self._buckets.setdefault(key, {
                "tokens": rule.max_requests,
                "last_refill": time.time(),
                "requests": []
            })

            now = time.time()
            window_start = now - rule.window_seconds

            if rule.algorithm == RateLimitAlgorithm.SLIDING_WINDOW:
                bucket["requests"] = [
                    t for t in bucket["requests"] if t > window_start
                ]
                bucket["requests"].append(now)
                used = len(bucket["requests"])
                remaining = max(0, rule.max_requests - used)

            elif rule.algorithm == RateLimitAlgorithm.TOKEN_BUCKET:
                elapsed = now - bucket["last_refill"]
                bucket["tokens"] = min(
                    rule.max_requests,
                    bucket["tokens"] + elapsed * (rule.max_requests / rule.window_seconds)
                )
                bucket["last_refill"] = now

                if bucket["tokens"] >= 1:
                    bucket["tokens"] -= 1
                    remaining = int(bucket["tokens"])
                    used = rule.max_requests - remaining
                else:
                    remaining = 0
                    used = rule.max_requests

            elif rule.algorithm == RateLimitAlgorithm.FIXED_WINDOW:
                if now - bucket["last_refill"] > rule.window_seconds:
                    bucket["requests"] = []
                    bucket["last_refill"] = now
                bucket["requests"].append(now)
                used = len(bucket["requests"])
                remaining = max(0, rule.max_requests - used)

            else:  # LEAKY_BUCKET
                elapsed = now - bucket["last_refill"]
                leak = int(elapsed * (rule.max_requests / rule.window_seconds))
                bucket["tokens"] = max(0, bucket["tokens"] - leak)
                bucket["last_refill"] = now
                remaining = int(rule.max_requests - bucket["tokens"])

                if remaining > 0:
                    bucket["tokens"] += 1
                    remaining -= 1
                    used = rule.max_requests - remaining
                else:
                    used = rule.max_requests

            if remaining <= 0:
                self._blocked[key] = now + rule.block_duration
                return False, {
                    "blocked": True, "remaining_seconds": rule.block_duration,
                    "retry_after": rule.block_duration
                }

            return True, {
                "limit": rule.max_requests, "remaining": remaining,
                "used": used, "reset": int(window_start + rule.window_seconds)
            }

    def reset(self, key: str):
        self._buckets.pop(key, None)
        self._blocked.pop(key, None)


class InputSanitizer:
    """输入清洗器"""

    SQL_KEYWORDS = [
        "SELECT", "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
        "UNION", "EXEC", "EXECUTE", "DECLARE", "TRUNCATE", "MERGE",
        "--", "/*", "*/", "xp_", "sp_"
    ]

    XSS_PATTERNS = [
        r"<script[^>]*>.*?</script>",
        r"javascript\s*:",
        r"on\w+\s*=",
        r"<iframe[^>]*>",
        r"<embed[^>]*>",
        r"<object[^>]*>",
        r"<link[^>]*>",
        r"expression\s*\(",
        r"eval\s*\(",
    ]

    @staticmethod
    def sanitize_html(text: str) -> str:
        """HTML 转义"""
        return html.escape(text, quote=True)

    @staticmethod
    def sanitize_sql(text: str) -> str:
        """SQL 注入防护"""
        sanitized = text
        for keyword in InputSanitizer.SQL_KEYWORDS:
            pattern = re.compile(r"\b" + keyword + r"\b", re.IGNORECASE)
            sanitized = pattern.sub(f"[FILTERED:{keyword}]", sanitized)
        patterns = [r"'", r'"', r";", r"--", r"/\*", r"\*/"]
        for pattern in patterns:
            sanitized = re.sub(pattern, "", sanitized)
        return sanitized

    @staticmethod
    def strip_xss(text: str) -> str:
        """移除 XSS 攻击代码"""
        sanitized = text
        for pattern in InputSanitizer.XSS_PATTERNS:
            sanitized = re.sub(pattern, "", sanitized, flags=re.IGNORECASE)
        return sanitized

    @staticmethod
    def sanitize_path(path: str) -> str:
        """路径穿越防护"""
        path = re.sub(r"\.{2,}[/\\]", "", path)
        path = re.sub(r"[<>:\"|?*]", "_", path)
        path = re.sub(r"\\+", "/", path)
        return path

    @staticmethod
    def sanitize_email(email: str) -> Optional[str]:
        """验证并清洗邮箱"""
        email = email.strip().lower()
        pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        if re.match(pattern, email) and len(email) <= 254:
            return email
        return None

    @staticmethod
    def sanitize_url(url: str) -> Optional[str]:
        """验证并清洗 URL"""
        url = url.strip()
        allowed_schemes = {"http", "https", "ftp"}
        pattern = r"^(https?|ftp)://[^\s/$.?#].[^\s]*$"
        if re.match(pattern, url) and len(url) <= 2048:
            return url
        return None

    @staticmethod
    def deep_sanitize(data: Any) -> Any:
        """递归清洗数据结构"""
        if isinstance(data, str):
            data = InputSanitizer.sanitize_html(data)
            data = InputSanitizer.strip_xss(data)
            return data
        elif isinstance(data, dict):
            return {k: InputSanitizer.deep_sanitize(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [InputSanitizer.deep_sanitize(item) for item in data]
        return data


class APIKeyManager:
    """API 密钥管理"""

    def __init__(self, key_prefix: str = "th_"):
        self.key_prefix = key_prefix
        self._keys: Dict[str, Dict[str, Any]] = {}
        self._cache: Dict[str, str] = {}  # hash -> user_id

    def generate_key(self, user_id: str, name: str = "",
                     permissions: List[str] = None,
                     expires_in: int = None) -> Dict[str, Any]:
        """生成 API 密钥"""
        raw_key = f"{self.key_prefix}{secrets.token_urlsafe(32)}"
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()

        key_info = {
            "user_id": user_id,
            "name": name,
            "key_hash": key_hash,
            "key_prefix": raw_key[:8],
            "permissions": permissions or ["read"],
            "created_at": time.time(),
            "expires_at": time.time() + expires_in if expires_in else None,
            "last_used": None,
            "usage_count": 0,
            "active": True
        }

        self._keys[raw_key] = key_info
        self._cache[key_hash] = user_id

        return {
            "api_key": raw_key,
            "key_id": key_hash[:12],
            "user_id": user_id,
            "name": name,
            "permissions": key_info["permissions"],
            "expires_at": key_info["expires_at"]
        }

    def validate_key(self, api_key: str) -> Optional[Dict[str, Any]]:
        """验证 API 密钥"""
        key_info = self._keys.get(api_key)
        if not key_info or not key_info["active"]:
            return None

        if key_info["expires_at"] and time.time() > key_info["expires_at"]:
            key_info["active"] = False
            return None

        key_info["last_used"] = time.time()
        key_info["usage_count"] += 1

        return {
            "user_id": key_info["user_id"],
            "permissions": key_info["permissions"],
            "usage_count": key_info["usage_count"]
        }

    def revoke_key(self, api_key: str) -> bool:
        """撤销 API 密钥"""
        key_info = self._keys.get(api_key)
        if key_info:
            key_info["active"] = False
            self._cache.pop(key_info["key_hash"], None)
            return True
        return False

    def rotate_key(self, old_key: str) -> Optional[Dict[str, Any]]:
        """轮换 API 密钥"""
        key_info = self._keys.get(old_key)
        if not key_info:
            return None

        self.revoke_key(old_key)
        return self.generate_key(
            user_id=key_info["user_id"],
            name=key_info.get("name", ""),
            permissions=key_info.get("permissions"),
        )

    def list_keys(self, user_id: str) -> List[Dict[str, Any]]:
        """列出用户的所有 API 密钥"""
        return [
            {
                "key_prefix": info["key_prefix"],
                "name": info["name"],
                "permissions": info["permissions"],
                "created_at": info["created_at"],
                "expires_at": info["expires_at"],
                "last_used": info["last_used"],
                "usage_count": info["usage_count"],
                "active": info["active"]
            }
            for info in self._keys.values()
            if info["user_id"] == user_id
        ]


class SecurityHeaders:
    """安全响应头"""

    HEADERS = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "X-XSS-Protection": "1; mode=block",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "Content-Security-Policy": (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self'; "
            "connect-src 'self' https:; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self';"
        ),
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Cross-Origin-Embedder-Policy": "require-corp",
    }

    @classmethod
    def get_all(cls) -> Dict[str, str]:
        return cls.HEADERS.copy()

    @classmethod
    def get_csp(cls) -> str:
        return cls.HEADERS["Content-Security-Policy"]

    @classmethod
    def apply(cls, headers: Dict[str, str], exclude: List[str] = None):
        """将安全头应用到响应头字典"""
        exclude = exclude or []
        for key, value in cls.HEADERS.items():
            if key not in exclude:
                headers[key] = value


class SecurityAuditor:
    """安全审计"""

    def __init__(self):
        self.audit_log: List[Dict[str, Any]] = []
        self.max_log_size = 10000

    def log_event(self, event_type: str, user_id: str = None,
                  ip: str = None, details: str = "", severity: str = "info"):
        entry = {
            "timestamp": time.time(),
            "event_type": event_type,
            "user_id": user_id,
            "ip": ip,
            "details": details,
            "severity": severity
        }
        self.audit_log.append(entry)

        if len(self.audit_log) > self.max_log_size:
            self.audit_log = self.audit_log[-self.max_log_size:]

    def query_events(self, event_type: str = None,
                     user_id: str = None,
                     severity: str = None,
                     hours: int = 24) -> List[Dict[str, Any]]:
        cutoff = time.time() - hours * 3600
        results = []

        for event in reversed(self.audit_log):
            if event["timestamp"] < cutoff:
                break
            if event_type and event["event_type"] != event_type:
                continue
            if user_id and event["user_id"] != user_id:
                continue
            if severity and event["severity"] != severity:
                continue
            results.append(event)

        return results

    def get_threat_summary(self, hours: int = 24) -> Dict[str, Any]:
        events = self.query_events(hours=hours)
        severities = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
        event_types = {}

        for event in events:
            sev = event["severity"]
            if sev in severities:
                severities[sev] += 1
            etype = event["event_type"]
            event_types[etype] = event_types.get(etype, 0) + 1

        return {
            "period_hours": hours,
            "total_events": len(events),
            "by_severity": severities,
            "by_type": event_types,
            "top_ips": self._top_ips(events, 10)
        }

    def _top_ips(self, events: List[Dict], limit: int = 10) -> List[Dict]:
        ip_counts: Dict[str, int] = {}
        for event in events:
            ip = event.get("ip", "unknown")
            ip_counts[ip] = ip_counts.get(ip, 0) + 1
        sorted_ips = sorted(ip_counts.items(), key=lambda x: x[1], reverse=True)
        return [{"ip": ip, "count": count} for ip, count in sorted_ips[:limit]]


rate_limiter = RateLimiter()
input_sanitizer = InputSanitizer()
api_key_manager = APIKeyManager()
security_auditor = SecurityAuditor()
security_headers = SecurityHeaders()
