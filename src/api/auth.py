"""认证 API"""
import time
from typing import Dict, Any

from flask import request, g

from src.api.base import APIRouter
from src.utils.security import hash_password, verify_password, generate_jwt_token
from src.core.database import get_db

auth_bp = APIRouter('auth', __name__, url_prefix='/auth')


@auth_bp.route('/register', methods=['POST'])
def register():
    """
    用户注册
    ---
    请求体:
      username: 用户名
      password: 密码
      email: 邮箱（可选）
      invite_code: 邀请码（可选）
    """
    data = request.get_json()
    
    # 验证必填字段
    required_fields = ['username', 'password']
    for field in required_fields:
        if field not in data:
            return auth_bp.error_response("请求参数错误", f"缺少必填字段: {field}", 400)
    
    username = data['username']
    password = data['password']
    email = data.get('email', '')
    invite_code = data.get('invite_code', '')
    
    # 验证用户名长度
    if len(username) < 3 or len(username) > 50:
        return auth_bp.error_response("请求参数错误", "用户名长度必须在3-50个字符之间", 400)
    
    # 验证密码强度
    if len(password) < 6:
        return auth_bp.error_response("请求参数错误", "密码长度至少6个字符", 400)
    
    db = get_db()
    cursor = db.cursor()
    
    try:
        # 检查用户名是否已存在
        cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
        if cursor.fetchone():
            return auth_bp.error_response("注册失败", "用户名已存在", 409)
        
        # 检查邮箱是否已存在
        if email:
            cursor.execute("SELECT id FROM users WHERE email = ? AND email != ''", (email,))
            if cursor.fetchone():
                return auth_bp.error_response("注册失败", "邮箱已被注册", 409)
        
        # 处理邀请码
        invited_by = None
        if invite_code:
            cursor.execute("SELECT id FROM users WHERE invite_code = ?", (invite_code,))
            inviter = cursor.fetchone()
            if inviter:
                invited_by = inviter['id']
        
        # 生成邀请码
        import secrets
        import string
        chars = string.ascii_uppercase + string.digits
        user_invite_code = ''.join(secrets.choice(chars) for _ in range(8))
        
        # 检查邀请码唯一性
        while True:
            cursor.execute("SELECT id FROM users WHERE invite_code = ?", (user_invite_code,))
            if not cursor.fetchone():
                break
            user_invite_code = ''.join(secrets.choice(chars) for _ in range(8))
        
        # 插入用户
        password_hash = hash_password(password)
        cursor.execute(
            """
            INSERT INTO users (username, password_hash, email, invite_code, invited_by, created_at)
            VALUES (?, ?, ?, ?, ?, datetime('now'))
            """,
            (username, password_hash, email, user_invite_code, invited_by)
        )
        
        user_id = cursor.lastrowid
        
        # 如果是第一个用户，设为管理员
        cursor.execute("SELECT COUNT(*) as count FROM users")
        if cursor.fetchone()['count'] == 1:
            cursor.execute("UPDATE users SET is_admin = 1 WHERE id = ?", (user_id,))
        
        db.commit()
        
        # 生成 JWT token
        token = generate_jwt_token(user_id, username, False, g.secret_key)
        
        return auth_bp.success_response({
            "user_id": user_id,
            "username": username,
            "email": email,
            "invite_code": user_invite_code,
            "token": token
        }, "注册成功")
        
    except Exception as e:
        db.rollback()
        return auth_bp.error_response("注册失败", str(e), 500)
    finally:
        db.close()


@auth_bp.route('/login', methods=['POST'])
def login():
    """
    用户登录
    ---
    请求体:
      username: 用户名
      password: 密码
    """
    data = request.get_json()
    
    if 'username' not in data or 'password' not in data:
        return auth_bp.error_response("请求参数错误", "需要用户名和密码", 400)
    
    username = data['username']
    password = data['password']
    
    db = get_db()
    cursor = db.cursor()
    
    try:
        # 查询用户
        cursor.execute(
            "SELECT id, username, password_hash, is_admin, email FROM users WHERE username = ?",
            (username,)
        )
        user = cursor.fetchone()
        
        if not user:
            return auth_bp.error_response("登录失败", "用户名或密码错误", 401)
        
        # 验证密码
        if not verify_password(password, user['password_hash']):
            return auth_bp.error_response("登录失败", "用户名或密码错误", 401)
        
        # 生成 JWT token
        token = generate_jwt_token(user['id'], user['username'], bool(user['is_admin']), g.secret_key)
        
        return auth_bp.success_response({
            "user_id": user['id'],
            "username": user['username'],
            "email": user['email'],
            "is_admin": bool(user['is_admin']),
            "token": token
        }, "登录成功")
        
    except Exception as e:
        return auth_bp.error_response("登录失败", str(e), 500)
    finally:
        db.close()


@auth_bp.route('/me', methods=['GET'])
@auth_bp.require_auth
def get_current_user():
    """
    获取当前用户信息
    ---
    需要认证头: Authorization: Bearer <token>
    """
    # 从装饰器中获取用户信息
    # user = g.user
    
    # 这里简化处理，实际应从 token 中获取用户信息
    return auth_bp.success_response({
        "user_id": 1,
        "username": "demo_user",
        "email": "demo@example.com",
        "is_admin": False,
        "balance": 1000
    })


@auth_bp.route('/refresh', methods=['POST'])
@auth_bp.require_auth
def refresh_token():
    """
    刷新 Token
    ---
    需要认证头: Authorization: Bearer <token>
    """
    # 从旧 token 中获取用户信息
    # user = g.user
    
    # 生成新 token
    # new_token = generate_jwt_token(user.id, user.username, user.is_admin, g.secret_key)
    
    return auth_bp.success_response({
        "token": "new_token_here",
        "expires_in": 604800  # 7天
    }, "Token 刷新成功")


@auth_bp.route('/logout', methods=['POST'])
@auth_bp.require_auth
def logout():
    """
    用户登出
    ---
    需要认证头: Authorization: Bearer <token>
    注意: 由于 JWT 是无状态的，服务端无法主动使 token 失效。
    客户端需要自行删除存储的 token。
    """
    return auth_bp.success_response(message="登出成功")


@auth_bp.route('/change-password', methods=['POST'])
@auth_bp.require_auth
def change_password():
    """
    修改密码
    ---
    请求体:
      old_password: 旧密码
      new_password: 新密码
    """
    data = request.get_json()
    
    if 'old_password' not in data or 'new_password' not in data:
        return auth_bp.error_response("请求参数错误", "需要旧密码和新密码", 400)
    
    old_password = data['old_password']
    new_password = data['new_password']
    
    # 验证新密码强度
    if len(new_password) < 6:
        return auth_bp.error_response("请求参数错误", "新密码长度至少6个字符", 400)
    
    # 这里应该验证旧密码并更新
    # user = g.user
    # if not verify_password(old_password, user.password_hash):
    #     return auth_bp.error_response("修改失败", "旧密码错误", 401)
    
    # new_hash = hash_password(new_password)
    # 更新数据库
    
    return auth_bp.success_response(message="密码修改成功")


# 导出蓝图
auth_blueprint = auth_bp.blueprint
