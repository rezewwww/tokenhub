"""SDK 代码生成器"""
import json
import re
from typing import Dict, List, Any, Optional
from dataclasses import dataclass


@dataclass
class Endpoint:
    """API 端点"""
    path: str
    method: str
    summary: str
    description: str
    parameters: List[Dict[str, Any]]
    request_body: Optional[Dict[str, Any]]
    responses: Dict[str, Any]


class SDKGenerator:
    """SDK 代码生成器"""
    
    def __init__(self, api_base_url: str, api_version: str = "v1"):
        self.api_base_url = api_base_url.rstrip('/')
        self.api_version = api_version
        self.endpoints: List[Endpoint] = []
    
    def add_endpoint(self, endpoint: Endpoint):
        """添加端点"""
        self.endpoints.append(endpoint)
    
    def generate_python_sdk(self) -> str:
        """生成 Python SDK"""
        code = '''"""
TokenHub Python SDK
Generated SDK for TokenHub API
"""
import requests
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
import json

class TokenHubError(Exception):
    """TokenHub API 错误"""
    def __init__(self, message: str, code: int = None, details: dict = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(self.message)

class TokenHubClient:
    """TokenHub API 客户端"""
    
    def __init__(
        self,
        api_key: str,
        base_url: str = "{base_url}",
        timeout: int = 30,
        max_retries: int = 3
    ):
        """
        初始化客户端
        
        Args:
            api_key: API 密钥
            base_url: API 基础 URL
            timeout: 请求超时时间（秒）
            max_retries: 最大重试次数
        """
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max_retries
        self._session = requests.Session()
        self._session.headers.update({{
            "Authorization": f"Bearer {{api_key}}",
            "Content-Type": "application/json"
        }})
    
    def _request(
        self,
        method: str,
        endpoint: str,
        **kwargs
    ) -> Dict[str, Any]:
        """发送请求"""
        url = f"{{self.base_url}}/{{endpoint}}"
        
        for attempt in range(self.max_retries):
            try:
                response = self._session.request(
                    method=method,
                    url=url,
                    timeout=self.timeout,
                    **kwargs
                )
                
                if response.status_code == 200:
                    return response.json()
                elif response.status_code == 429:
                    import time
                    time.sleep(2 ** attempt)
                    continue
                else:
                    error_data = response.json() if response.content else {{}}
                    raise TokenHubError(
                        message=error_data.get("message", "Unknown error"),
                        code=response.status_code,
                        details=error_data
                    )
            except requests.exceptions.RequestException as e:
                if attempt == self.max_retries - 1:
                    raise TokenHubError(message=str(e))
                import time
                time.sleep(2 ** attempt)
        
        raise TokenHubError(message="Max retries exceeded")
    
    def _get(self, endpoint: str, params: dict = None) -> Dict[str, Any]:
        """GET 请求"""
        return self._request("GET", endpoint, params=params)
    
    def _post(self, endpoint: str, json: dict = None, **kwargs) -> Dict[str, Any]:
        """POST 请求"""
        return self._request("POST", endpoint, json=json, **kwargs)
    
    def _put(self, endpoint: str, json: dict = None) -> Dict[str, Any]:
        """PUT 请求"""
        return self._request("PUT", endpoint, json=json)
    
    def _delete(self, endpoint: str) -> Dict[str, Any]:
        """DELETE 请求"""
        return self._request("DELETE", endpoint)

    """.format(base_url=self.api_base_url)
        
        # 生成各模块代码
        code += self._generate_auth_module()
        code += self._generate_chat_module()
        code += self._generate_usage_module()
        
        return code
    
    def _generate_auth_module(self) -> str:
        """生成认证模块"""
        return '''
    # ========== 认证相关 ==========
    
    def register(
        self,
        username: str,
        password: str,
        email: str = None,
        invite_code: str = None
    ) -> Dict[str, Any]:
        """
        用户注册
        
        Args:
            username: 用户名
            password: 密码
            email: 邮箱（可选）
            invite_code: 邀请码（可选）
        
        Returns:
            用户信息和 Token
        """
        data = {"username": username, "password": password}
        if email:
            data["email"] = email
        if invite_code:
            data["invite_code"] = invite_code
        
        return self._post("/auth/register", json=data)
    
    def login(self, username: str, password: str) -> Dict[str, Any]:
        """
        用户登录
        
        Args:
            username: 用户名
            password: 密码
        
        Returns:
            用户信息和 Token
        """
        return self._post("/auth/login", json={
            "username": username,
            "password": password
        })
    
    def get_current_user(self) -> Dict[str, Any]:
        """获取当前用户信息"""
        return self._get("/auth/me")
    
    def refresh_token(self) -> Dict[str, Any]:
        """刷新 Token"""
        return self._post("/auth/refresh")
    
    def change_password(self, old_password: str, new_password: str) -> Dict[str, Any]:
        """
        修改密码
        
        Args:
            old_password: 旧密码
            new_password: 新密码
        
        Returns:
            操作结果
        """
        return self._post("/auth/change-password", json={{
            "old_password": old_password,
            "new_password": new_password
        }})
'''
    
    def _generate_chat_module(self) -> str:
        """生成聊天模块"""
        return '''
    # ========== AI 聊天相关 ==========
    
    def chat_completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        stream: bool = False,
        temperature: float = None,
        max_tokens: int = None,
        top_p: float = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        聊天补全（兼容 OpenAI 格式）
        
        Args:
            model: 模型名称
            messages: 消息列表 [{"role": "user", "content": "..."}]
            stream: 是否流式响应
            temperature: 温度参数
            max_tokens: 最大 Token 数
            top_p: Top-p 采样
        
        Returns:
            聊天响应
        """
        data = {
            "model": model,
            "messages": messages,
            "stream": stream
        }
        
        if temperature is not None:
            data["temperature"] = temperature
        if max_tokens is not None:
            data["max_tokens"] = max_tokens
        if top_p is not None:
            data["top_p"] = top_p
        
        data.update(kwargs)
        
        return self._post("/v1/chat/completions", json=data)
    
    def chat_stream(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = None,
        max_tokens: int = None,
        **kwargs
    ):
        """
        流式聊天（返回生成器）
        
        Args:
            model: 模型名称
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大 Token 数
        
        Yields:
            流式响应片段
        """
        import requests
        
        data = {{
            "model": model,
            "messages": messages,
            "stream": True
        }}
        
        if temperature is not None:
            data["temperature"] = temperature
        if max_tokens is not None:
            data["max_tokens"] = max_tokens
        
        data.update(kwargs)
        
        url = f"{{self.base_url}}/v1/chat/completions"
        
        with self):
                        data_str = line[6:]
                        if data_str.strip() == '[DONE]':
                            break
                        try:
                            yield json.loads(data_str)
                        except json.JSONDecodeError:
                            continue
'''
    
    def _generate_usage_module(self) -> str:
        """生成用量模块"""
        return '''
    # ========== 用量相关 ==========
    
    def get_usage(
        self,
        start_date: str = None,
        end_date: str = None
    ) -> Dict[str, Any]:
        """
        获取用量统计
        
        Args:
            start_date: 开始日期（YYYY-MM-DD）
            end_date: 结束日期（YYYY-MM-DD）
        
        Returns:
            用量统计数据
        """
        params = {{}}
        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date
        
        return self._get("/v1/usage", params=params)
    
    def get_balance(self) -> Dict[str, Any]:
        """获取账户余额"""
        return self._get("/v1/balance")
    
    def get_models(self) -> List[Dict[str, Any]]:
        """获取可用模型列表"""
        return self._get("/v1/models").get("data", [])
    
    def get_model_info(self, model: str) -> Dict[str, Any]:
        """
        获取模型详情
        
        Args:
            model: 模型名称
        
        Returns:
            模型信息
        """
        return self._get(f"/v1/models/{{model}}")


# 便捷函数
def create_client(api_key: str, **kwargs) -> TokenHubClient:
    """
    创建 TokenHub 客户端
    
    Args:
        api_key: API 密钥
        **kwargs: 其他参数
    
    Returns:
        TokenHubClient 实例
    """
    return TokenHubClient(api_key=api_key, **kwargs)
'''
    
    def generate_typescript_sdk(self) -> str:
        """生成 TypeScript SDK"""
        return '''/**
 * TokenHub TypeScript SDK
 */

export interface TokenHubConfig {
  apiKey: string;
  baseUrl?: string;
  timeout?: number;
  maxRetries?: number;
}

export class TokenHubError extends Error {
  code?: number;
  details?: Record<string, any>;
  
  constructor(message: string, code?: number, details?: Record<string, any>) {
    super(message);
    this.name = 'TokenHubError';
    this.code = code;
    this.details = details;
  }
}

export interface ChatMessage {
  role: 'system' | 'user' | 'assistant';
  content: string;
}

export interface ChatCompletionOptions {
  model: string;
  messages: ChatMessage[];
  stream?: boolean;
  temperature?: number;
  maxTokens?: number;
  topP?: number;
}

export class TokenHubClient {
  private apiKey: string;
  private baseUrl: string;
  private timeout: number;
  private maxRetries: number;

  constructor(config: TokenHubConfig) {
    this.apiKey = config.apiKey;
    this.baseUrl = config.baseUrl || '{base_url}';
    this.timeout = config.timeout || 30000;
    this.maxRetries = config.maxRetries || 3;
  }

  private async request<T>(
    method: string,
    endpoint: string,
    data?: any
  ): Promise<T> {
    const url = `${{this.baseUrl}}/${{endpoint}}`;
    
    for (let attempt = 0; attempt < this.maxRetries; attempt++) {
      try {
        const response = await fetch(url, {{
          method,
          headers: {{
            'Authorization': `Bearer ${{this.apiKey}}`,
            'Content-Type': 'application/json'
          }},
          body: data ? JSON.stringify(data) : undefined,
          signal: AbortSignal.timeout(this.timeout)
        }});

        if (response.ok) {{
          return await response.json();
        }} else if (response.status === 429) {{
          await new Promise(resolve => setTimeout(resolve, Math.pow(2, attempt) * 1000));
          continue;
        }} else {{
          const error = await response.json().catch(() => ({{}}));
          throw new TokenHubError(
            error.message || 'Unknown error',
            response.status,
            error
          );
        }}
      }} catch (e) {{
        if (attempt === this.maxRetries - 1) throw e;
        await new Promise(resolve => setTimeout(resolve, Math.pow(2, attempt) * 1000));
      }}
    }}
    
    throw new TokenHubError('Max retries exceeded');
  }

  // Auth methods
  async register(username: string, password: string, email?: string) {{
    return this.request('/auth/register', 'POST', {{ username, password, email }});
  }}

  async login(username: string, password: string) {{
    return this.request('/auth/login', 'POST', {{ username, password }});
  }}

  async getCurrentUser() {{
    return this.request('/auth/me', 'GET');
  }}

  // Chat methods
  async chatCompletion(options: ChatCompletionOptions) {{
    return this.request('/v1/chat/completions', 'POST', options);
  }}

  async *chatStream(options: ChatCompletionOptions) {{
    const response = await fetch(
      `${{this.baseUrl}}/v1/chat/completions`,
      {{
        method: 'POST',
        headers: {{
          'Authorization': `Bearer ${{this.apiKey}}`,
          'Content-Type': 'application/json'
        }},
        body: JSON.stringify({{ ...options, stream: true }})
      }}
    );

    const reader = response.body?.getReader();
    if (!reader) throw new Error('No response body');

    const decoder = new TextDecoder();
    
    while (true) {{
      const {{ done, value }} = await reader{
          const data = line.slice(6);
          if (data === '[DONE]') return;
          yield JSON.parse(data);
        }}
      }}
    }}
  }}

  // Usage methods
  async getUsage(startDate?: string, endDate?: string) {{
    const params = new URLSearchParams();
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    
    return this.request(`/v1/usage?${{params}}`, 'GET');
  }}

  async getBalance() {{
    return this.request('/v1/balance', 'GET');
  }}

  async getModels() {{
    const response = await this.request<{{{
  return new TokenHubClient(config);
}}
'''.format(base_url=self.api_base_url)
    
    def generate_openapi_spec(self) -> Dict[str, Any]:
        """生成 OpenAPI 规范"""
        paths = {}
        
        for endpoint in self.endpoints:
            path = endpoint.path
            method = endpoint.method.lower()
            
            paths[path] = {
                method: {
                    "summary": endpoint.summary,
                    "description": endpoint.description,
                    "parameters": endpoint.parameters,
                    "requestBody": endpoint.request_body,
                    "responses": endpoint.responses,
                    "security": [{"BearerAuth": []}]
                }
            }
        
        return {
            "openapi": "3.0.0",
            "info": {
                "title": "TokenHub API",
                "version": self.api_version,
                "description": "AI API 中转站服务"
            },
            "servers": [{"url": self.api_base_url}],
            "paths": paths,
            "components": {
                "securitySchemes": {
                    "BearerAuth": {
                        "type": "http",
                        "scheme": "bearer",
                        "bearerFormat": "JWT"
                    }
                }
            }
        }


# 示例使用
if __name__ == "__main__":
    generator = SDKGenerator(
        api_base_url="https://api.example.com",
        api_version="v2.0"
    )
    
    # 添加端点
    generator.add_endpoint(Endpoint(
        path="/v1/chat/completions",
        method="POST",
        summary="聊天补全",
        description="创建聊天补全请求",
        parameters=[],
        request_body={
            "required": True,
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "model": {"type": "string"},
                            "messages": {"type": "array"}
                        }
                    }
                }
            }
        },
        responses={
            "200": {"description": "成功"},
            "400": {"description": "请求错误"},
            "401": {"description": "认证失败"}
        }
    ))
    
    # 生成代码
    print(generator.generate_python_sdk())
