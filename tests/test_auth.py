"""认证 API 测试"""
import pytest
from tests.conftest import TestUtils, assert_response_success, assert_response_error


def test_register_success(client):
    """测试注册成功"""
    user_data = {
        'username': 'newuser',
        'password': 'password123',
        'email': 'newuser@example.com'
    }
    
    response = client.post('/api/auth/register', json=user_data)
    data = assert_response_success(response)
    
    assert 'user_id' in data['data']
    assert data['data']['username'] == 'newuser'
    assert 'token' in data['data']


def test_register_missing_fields(client):
    """测试注册缺少必填字段"""
    # 缺少用户名
    response = client.post('/api/auth/register', json={'password': 'password123'})
    assert_response_error(response)
    
    # 缺少密码
    response = client.post('/api/auth/register', json={'username': 'testuser'})
    assert_response_error(response)


def test_register_duplicate_username(client):
    """测试注册重复用户名"""
    # 第一次注册
    user_data = {
        'username': 'duplicate',
        'password': 'password123'
    }
    client.post('/api/auth/register', json=user_data)
    
    # 第二次注册相同用户名
    response = client.post('/api/auth/register', json=user_data)
    assert_response_error(response, 409)


def test_register_invalid_username(client):
    """测试注册无效用户名"""
    # 用户名太短
    response = client.post('/api/auth/register', json={
        'username': 'ab',
        'password': 'password123'
    })
    assert_response_error(response)
    
    # 用户名太长
    response = client.post('/api/auth/register', json={
        'username': 'a' * 51,
        'password': 'password123'
    })
    assert_response_error(response)


def test_register_invalid_password(client):
    """测试注册无效密码"""
    response = client.post('/api/auth/register', json={
        'username': 'testuser',
        'password': '123'
    })
    assert_response_error(response)


def test_login_success(client):
    """测试登录成功"""
    # 先注册用户
    TestUtils.create_test_user(client)
    
    # 登录
    response = client.post('/api/auth/login', json={
        'username': 'testuser',
        'password': 'testpass123'
    })
    data = assert_response_success(response)
    
    assert 'token' in data['data']
    assert data['data']['username'] == 'testuser'


def test_login_wrong_password(client):
    """测试登录密码错误"""
    # 先注册用户
    TestUtils.create_test_user(client)
    
    # 使用错误密码登录
    response = client.post('/api/auth/login', json={
        'username': 'testuser',
        'password': 'wrongpassword'
    })
    assert_response_error(response, 401)


def test_login_nonexistent_user(client):
    """测试登录不存在的用户"""
    response = client.post('/api/auth/login', json={
        'username': 'nonexistent',
        'password': 'password123'
    })
    assert_response_error(response, 401)


def test_get_current_user_unauthorized(client):
    """测试未授权获取用户信息"""
    response = client.get('/api/auth/me')
    assert response.status_code in [401, 403]


def test_refresh_token_unauthorized(client):
    """测试未授权刷新 token"""
    response = client.post('/api/auth/refresh')
    assert response.status_code in [401, 403]


def test_logout_unauthorized(client):
    """测试未授权登出"""
    response = client.post('/api/auth/logout')
    assert response.status_code in [401, 403]


def test_change_password_unauthorized(client):
    """测试未授权修改密码"""
    response = client.post('/api/auth/change-password', json={
        'old_password': 'old',
        'new_password': 'new'
    })
    assert response.status_code in [401, 403]


def test_change_password_invalid(client):
    """测试修改密码参数无效"""
    # 这里需要先获取认证 token
    token = TestUtils.get_auth_token(client)
    headers = {'Authorization': f'Bearer {token}'}
    
    # 缺少必填字段
    response = client.post('/api/auth/change-password', 
                          json={'old_password': 'old'},
                          headers=headers)
    assert_response_error(response)
    
    # 新密码太短
    response = client.post('/api/auth/change-password',
                          json={'old_password': 'old', 'new_password': '123'},
                          headers=headers)
    assert_response_error(response)


def test_register_with_invite_code(client):
    """测试使用邀请码注册"""
    # 先创建一个用户获取邀请码
    response1 = TestUtils.create_test_user(client)
    invite_code = response1.get_json()['data']['invite_code']
    
    # 使用邀请码注册新用户
    response2 = client.post('/api/auth/register', json={
        'username': 'invited_user',
        'password': 'password123',
        'invite_code': invite_code
    })
    assert_response_success(response2)


def test_concurrent_registration(client):
    """测试并发注册"""
    import threading
    
    results = []
    
    def register_user(username):
        response = client.post('/api/auth/register', json={
            'username': username,
            'password': 'password123'
        })
        results.append((username, response.status_code))
    
    # 创建多个线程同时注册
    threads = []
    for i in range(3):
        t = threading.Thread(target=register_user, args=(f'user{i}',))
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    # 检查结果
    success_count = sum(1 for _, status in results if status == 200)
    assert success_count == 3, f"并发注册失败，结果: {results}"
