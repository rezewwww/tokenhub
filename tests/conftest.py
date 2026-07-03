"""测试配置和工具"""
import pytest
import tempfile
import os
from pathlib import Path

from flask import Flask
from config.settings import settings


@pytest.fixture
def app():
    """创建测试应用"""
    # 创建临时数据库
    db_fd, db_path = tempfile.mkstemp()
    
    # 临时修改配置
    original_db_type = settings.DB_TYPE
    original_sqlite_path = settings.SQLITE_PATH
    
    settings.DB_TYPE = "sqlite"
    settings.SQLITE_PATH = Path(db_path)
    
    # 创建应用
    from app_optimized import create_app
    app = create_app()
    app.config['TESTING'] = True
    app.config['SECRET_KEY'] = 'test-secret-key'
    
    with app.app_context():
        # 初始化数据库
        from src.core.database import init_db
        init_db()
    
    yield app
    
    # 清理
    os.close(db_fd)
    os.unlink(db_path)
    
    # 恢复配置
    settings.DB_TYPE = original_db_type
    settings.SQLITE_PATH = original_sqlite_path


@pytest.fixture
def client(app):
    """测试客户端"""
    return app.test_client()


@pytest.fixture
def runner(app):
    """CLI 测试运行器"""
    return app.test_cli_runner()


@pytest.fixture
def auth_headers():
    """获取认证头（模拟）"""
    return {'Authorization': 'Bearer test-token'}


@pytest.fixture
def test_user():
    """测试用户数据"""
    return {
        'username': 'testuser',
        'password': 'testpass123',
        'email': 'test@example.com'
    }


@pytest.fixture
def test_api_key():
    """测试 API Key"""
    return 'sk-test-api-key-1234567890abcdef'


class TestUtils:
    """测试工具类"""
    
    @staticmethod
    def create_test_user(client, user_data=None):
        """创建测试用户"""
        if user_data is None:
            user_data = {
                'username': 'testuser',
                'password': 'testpass123',
                'email': 'test@example.com'
            }
        
        response = client.post('/api/auth/register', json=user_data)
        return response
    
    @staticmethod
    def login_test_user(client, username='testuser', password='testpass123'):
        """登录测试用户"""
        response = client.post('/api/auth/login', json={
            'username': username,
            'password': password
        })
        return response
    
    @staticmethod
    def get_auth_token(client):
        """获取认证 token"""
        # 先注册用户
        TestUtils.create_test_user(client)
        
        # 登录获取 token
        response = TestUtils.login_test_user(client)
        data = response.get_json()
        return data['data']['token']


def assert_response_success(response, status_code=200):
    """断言响应成功"""
    assert response.status_code == status_code
    data = response.get_json()
    assert data['success'] is True
    return data


def assert_response_error(response, status_code=400):
    """断言响应错误"""
    assert response.status_code == status_code
    data = response.get_json()
    assert data['success'] is False
    return data
