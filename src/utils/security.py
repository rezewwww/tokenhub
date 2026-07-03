"""安全工具模块"""
import bcrypt
import jwt
import secrets
import string
from datetime import datetime, timedelta
from typing import Optional, Dict, Any


def hash_password(password: str) -> str:
    """哈希密码"""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode(), salt).decode()


def verify_password(password: str, hashed: str) -> bool:
    """验证密码"""
    return bcrypt.checkpw(password.encode(), hashed.encode())


def generate_api_key(prefix: str = "sk") -> str:
    """生成 API Key"""
    random_part = secrets.token_urlsafe(32)
    return f"{prefix}-{random_part}"


def generate_jwt_token(user_id: int, username: str, is_admin: bool = False, secret_key: str = "") -> str:
    """生成 JWT Token"""
    payload = {
        "user_id": user_id,
        "username": username,
        "is_admin": is_admin,
        "exp": datetime.utcnow() + timedelta(days=7),
        "iat": datetime.utcnow()
    }
    return jwt.encode(payload, secret_key, algorithm="HS256")


def verify_jwt_token(token: str, secret_key: str) -> Optional[Dict[str, Any]]:
    """验证 JWT Token"""
    try:
        payload = jwt.decode(token, secret_key, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def generate_invite_code(length: int = 8) -> str:
    """生成邀请码"""
    chars = string.ascii_uppercase + string.digits
    return ''.join(secrets.choice(chars) for _ in range(length))


def mask_api_key(api_key: str) -> str:
    """脱敏 API Key"""
    if len(api_key) <= 8:
        return "***"
    return f"{api_key[:6]}...{api_key[-4:]}"
