"""API 插件系统"""
from typing import Dict, Any, Callable, List, Optional, Type
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
import importlib
import inspect
from functools import wraps


class PluginHook(Enum):
    """插件钩子类型"""
    # 请求生命周期
    BEFORE_REQUEST = "before_request"
    AFTER_REQUEST = "after_request"
    
    # 认证
    AUTHENTICATE = "authenticate"
    AUTHORIZE = "authorize"
    
    # 限流
    CHECK_RATE_LIMIT = "check_rate_limit"
    
    # 路由
    ROUTE_REQUEST = "route_request"
    
    # AI 代理
    BEFORE_AI_CALL = "before_ai_call"
    AFTER_AI_CALL = "after_ai_call"
    
    # 缓存
    BEFORE_CACHE_LOOKUP = "before_cache_lookup"
    AFTER_CACHE_LOOKUP = "after_cache_lookup"
    
    # 错误处理
    ON_ERROR = "on_error"
    
    # 日志
    ON_REQUEST_LOG = "on_request_log"
    ON_RESPONSE_LOG = "on_response_log"
    
    # WebSocket
    WS_CONNECT str
    description: str
    author: str = ""
    website: str = ""
    license: str = "MIT"
    dependencies: List[str] = field(default_factory=list)
    config_schema: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HookContext:
    """钩子上下文"""
    request_id: str
    user_id: Optional[int]
    api_key: Optional[str]
    method: str
    path: str
    params:class BasePlugin(ABC):
    """插件基类"""
    
    def __init__(self):
        self._enabled = True
        self._config = {}
        self._hooks: Dict[ def enabled(self, value: bool):
        self._enabled = value
    
    def configure(self, config: Dict[str, Any]):
        """配置插件"""
        self._config = config
        self._validate_config()
    
    def _validate_config(self):
        """验证配置"""
        required_fields = self.metadata.config_schema.get("required", [])
        for field_name in required_fields:
            if field_name not in self._config:
                raise ValueError(f"插件 {self.metadata.name} 缺少必填配置: {field_name}")
    
    def register_hook(self, hook_type: PluginHook, handler: Callable):
        """注册钩子处理函数"""
        if hook_type not in self._hooks:
            self._hooks[hook_type] = []
        self._hooks[hook_type].append(handler)
    
    def unregister_hook(self, hook_type: PluginHook, handler: Callable):
        """注销钩子处理函数"""
        if hook_type in self._hooks:
            self._hooks[hook_type].remove(handler)
    
    async def execute_hook(self, hook_type: PluginHook, context: HookContext) -> Any:
        """执行钩子"""
        if not self._enabled:
            return context
        
        handlers = self._hooks.get(hook_type, [])
        for handler in handlers:
            if inspect.iscoroutinefunction(handler):
                context = await handler(self, context)
            else:
                context = handler(self, context)
        
        return context
    
    # 生命周期方法
    async def on_load(self):
        """插件加载时调用"""
        pass
    
    async def on_unload(self):
        """插件卸载时调用"""
        pass
    
    async def on_enable(self):
        """插件启用时调用"""
        pass
    
    async def on_disable(self):
        """插件禁用时调用"""
        pass


class PluginManager:
    """插件管理器"""
    
    def __init__(self):
        self._plugins: Dict[str, BasePlugin] = {}
        self._hook_handlers: Dict[PluginHook, List[tuple]] = {}
    
    def register_plugin(self, plugin: BasePlugin):
        """注册插件"""
        plugin_id = plugin.metadata.name
        
        if plugin_id in self._plugins:
            raise ValueError(f"插件 {plugin_id} 已存在")
        
        self._plugins[plugin_id] = plugin
        
        # 自动注册所有带装饰器的钩子
        for hook_type in PluginHook:
            method_name = f"on_{hook_type.value}"
            if hasattr(plugin, method_name):
                method = getattr(plugin, method_name)
                if callable(method):
                    self.register_hook(hook_type, plugin_id, method)
    
    def unregister_plugin(self, plugin_id: str):
        """注销插件"""
        if plugin_id in self._plugins:
            plugin = self._plugins[plugin_id]
            
            # 取消注册所有钩子
            for hook_type in list(self._hook_handlers.keys()):
                handlers = self._hook_handlers[hook_type]
                self._hook_handlers[hook_type] = [
                    h for h in handlers if h[0] != plugin_id
                ]
            
            del self._plugins[plugin_id]
    
    def get_plugin(self, plugin_id: str) -> Optional[BasePlugin]:
        """获取插件"""
        return self._plugins.get(plugin_id)
    
    def enable_plugin(self, plugin_id: str):
        """启用插件"""
        plugin = self.get_plugin(plugin_id)
        if plugin:
            plugin.enabled = True
    
    def disable_plugin(self, plugin_id: str):
        """禁用插件"""
        plugin = self.get_plugin(plugin_id)
        if plugin:
            plugin.enabled = False
    
    def register_hook(self, hook_type: PluginHook, plugin_id: str, handler: Callable):
        """注册钩子处理函数"""
        if hook_type not in self._hook_handlers:
            self._hook_handlers[hook_type] = []
        self._hook_handlers[hook_type].append((plugin_id, handler))
    
    async def execute_hooks(
        self,
        hook_type: PluginHook,
        context: HookContext
    ) -> HookContext:
        """执行所有插件的钩子"""
        handlers = self._hook_handlers.get(hook_type, [])
        
        for plugin_id, handler in handlers:
            plugin = self.get_plugin(plugin_id)
            if plugin and plugin.enabled:
                try:
                    if inspect.iscoroutinefunction(handler):
                        context = await handler(context)
                    else:
                        context = handler(context)
                except Exception as e:
                    context.error = e
        
        return context
    
    def get_all_plugins(self) -> List[Dict[str, Any]]:
        """获取所有插件信息"""
        return [
            {
                "id": plugin.metadata.name,
                "name": plugin.metadata.name,
                "version": plugin.metadata.version,
                "description": plugin.metadata.description,
                "author": plugin.metadata.author,
                "enabled": plugin.enabled,
                "hooks": [h.value for h in self._hook_handlers.keys() 
                         if any(pid == plugin.metadata.name for pid, _ in self._hook_handlers[h])]
            }
            for plugin in self._plugins.values()
        ]


def hook(hook_type: PluginHook):
    """钩子装饰器"""
    def decorator(func: Callable) -> Callable:
        func._plugin_hook = hook_type
        return func
    return decorator


class ExamplePlugin(BasePlugin):
    """示例插件"""
    
    @property
",
            config_schema={
                "required": ["api_key"],
                "properties": {
                    "api_key": {"type": "string"},
                    "enabled_features": {"type": "array"}
                }
            }
        )
    
    @hook(PluginHook.BEFORE_REQUEST)
    async def on_before_request(self, context: HookContext) -> HookContext:
        """请求前处理"""
        context.metadata["plugin_processed"] = True
        return context
    
    @hook(PluginHook.ON_ERROR)
    async def on_error(self, context: HookContext) -> HookContext:
        """错误处理"""
        if context.error:
            print(f"Plugin caught error: {context.error}")
        return context


# 全局插件管理器
plugin_manager = PluginManager()
