"""API 路由基类"""
from typing import Dict, Any, Optional
from flask import Blueprint, request, jsonify, current_app
import time

from src.utils.performance import PerformanceTimer, metrics_collector


class BaseBlueprint:
    """蓝图基类"""
    
    def __init__(self, name: str, import_name: str, url_prefix: str = ""):
        self.blueprint = Blueprint(name, import_name, url_prefix=url_prefix)
        self.register_routes()
        self.register_error_handlers()
    
    def register_routes(self):
        """注册路由（子类实现）"""
        pass
    
    def register_error_handlers(self):
        """注册错误处理器"""
        @self.blueprint.errorhandler(400)
        def bad_request(error):
            return self.error_response("请求参数错误", str(error), 400)
        
        @self.blueprint.errorhandler(401)
        def unauthorized(error):
            return self.error_response("认证失败", "请提供有效的认证信息", 401)
        
        @self.blueprint.errorhandler(403)
        def forbidden(error):
            return self.error_response("权限不足", "您没有执行此操作的权限", 403)
        
        @self.blueprint.errorhandler(404)
        def not_found(error):
            return self.error_response("资源不存在", "请求的资源不存在", 404)
        
        @self.blueprint.errorhandler(429)
        def too_many_requests(error):
            return self.error_response("请求过于频繁", "请稍后再试", 429)
        
        @self.blueprint.errorhandler(500)
        def internal_error(error):
            current_app.logger.error(f"服务器内部错误: {error}")
            return self.error_response("服务器内部错误", "请稍后重试", 500)
    
    def success_response(self, data: Any = None, message: str = "成功", 
                        meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """成功响应"""
        response = {
            "success": True,
            "message": message,
            "data": data,
            "timestamp": int(time.time())
        }
        if meta:
            response["meta"] = meta
        return response
    
    def error_response(self, error: str, message: str, code: int = 400, 
                      details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """错误响应"""
        response = {
            "success": False,
            "error": error,
            "message": message,
            "code": code,
            "timestamp": int(time.time())
        }
        if details:
            response["details"] = details
        return response, code
    
    def require_auth(self, func):
        """认证装饰器"""
        from functools import wraps
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get('Authorization')
            if not auth_header or not auth_header.startswith('Bearer '):
                return self.error_response("认证失败", "请提供有效的 Bearer Token", 401)
            
            token = auth_header[7:]  # 移除 'Bearer ' 前缀
            # 这里应该验证 token
            # user = verify_token(token)
            # if not user:
            #     return self.error_response("认证失败", "Token 无效或已过期", 401)
            
            # 将用户信息添加到请求上下文
            # g.user = user
            
            return func(*args, **kwargs)
        return wrapper
    
    def rate_limit(self, limit: int = 60, per: int = 60):
        """限流装饰器"""
        from functools import wraps
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            # 这里应该实现限流逻辑
            # identifier = get_client_identifier()
            # if not check_rate_limit(identifier, limit, per):
            #     return self.error_response("请求过于频繁", "请稍后再试", 429)
            return func(*args, **kwargs)
        return wrapper
    
    def validate_schema(self, schema_class):
        """请求验证装饰器"""
        from functools import wraps
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                data = request.get_json()
                schema = schema_class()
                validated_data = schema.load(data)
                request.validated_data = validated_data
            except ValidationError as e:
                return self.error_response("请求参数错误", str(e), 400)
            return func(*args, **kwargs)
        return wrapper
    
    def track_performance(self, func):
        """性能追踪装饰器"""
        from functools import wraps
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.perf_counter()
            
            try:
                response = func(*args, **kwargs)
                duration = time.perf_counter() - start_time
                
                # 记录指标
                metrics_collector.record_request(duration)
                
                # 添加性能头
                if isinstance(response, tuple) and len(response) == 2:
                    data, status = response
                    if isinstance(data, dict):
                        data['_meta'] = data.get('_meta', {})
                        data['_meta']['duration'] = round(duration * 1000, 2)  # 毫秒
                        return data, status
                elif isinstance(response, dict):
                    response['_meta'] = response.get('_meta', {})
                    response['_meta']['duration'] = round(duration * 1000, 2)
                
                return response
            except Exception as e:
                duration = time.perf_counter() - start_time
                metrics_collector.record_request(duration)
                metrics_collector.record_error()
                raise e
        
        return wrapper


class APIRouter(BaseBlueprint):
    """API 路由器"""
    
    def __init__(self, name: str, import_name: str, url_prefix: str = ""):
        super().__init__(name, import_name, url_prefix)
        self.routes = []
    
    def route(self, rule: str, **options):
        """路由装饰器"""
        def decorator(func):
            endpoint = options.pop('endpoint', None)
            self.blueprint.add_url_rule(rule, endpoint, func, **options)
            
            # 记录路由信息
            self.routes.append({
                'rule': rule,
                'endpoint': endpoint or func.__name__,
                'methods': options.get('methods', ['GET']),
                'description': func.__doc__ or ''
            })
            
            return func
        return decorator
    
    def get_routes(self):
        """获取所有路由信息"""
        return self.routes
    
    def generate_openapi_spec(self) -> Dict[str, Any]:
        """生成 OpenAPI 规范"""
        spec = {
            "paths": {},
            "components": {
                "schemas": {},
                "securitySchemes": {
                    "BearerAuth": {
                        "type": "http",
                        "scheme": "bearer",
                        "bearerFormat": "JWT"
                    }
                }
            },
            "security": [{"BearerAuth": []}]
        }
        
        for route in self.routes:
            path = route['rule']
            methods = route['methods']
            
            spec["paths"][path] = {}
            for method in methods:
                spec["paths"][path][method.lower()] = {
                    "summary": route['description'].split('\n')[0] if route['description'] else "",
                    "description": route['description'] or "",
                    "responses": {
                        "200": {
                            "description": "成功响应",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "success": {"type": "boolean"},
                                            "data": {"type": "object"},
                                            "message": {"type": "string"}
                                        }
                                    }
                                }
                            }
                        },
                        "400": {"description": "请求参数错误"},
                        "401": {"description": "认证失败"},
                        "403": {"description": "权限不足"},
                        "404": {"description": "资源不存在"},
                        "429": {"description": "请求过于频繁"},
                        "500": {"description": "服务器内部错误"}
                    }
                }
        
        return spec
