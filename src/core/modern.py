"""现代化改进：异步支持、TypeScript 类型、GraphQL"""
import os
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict
from enum import Enum
import json


class ModelProvider(Enum):
    """AI 模型提供商"""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    DEEPSEEK = "deepseek"
    META = "meta"
    MISTRAL = "mistral"
    ALIBABA = "alibaba"


@dataclass
class ModelInfo:
    """模型信息"""
    id: str
    name: str
    provider: ModelProvider
    context_length: int
    max_tokens: int
    supports_streaming: bool = True
    supports_function_calling: bool = False
    supports_vision: bool = False
    is_multimodal: bool = False
    pricing_input: int = 1  # 分/1K tokens
    pricing_output: int = 2  # 分/1K tokens
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        data['provider'] = self.provider.value
        return data


@dataclass
class ChatMessage:
    """聊天消息"""
    role: str  # system, user, assistant
    content: str
    name: Optional[str] = None
    function_call: Optional[Dict[str, Any]] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = {'role': self.role, 'content': self.content}
        if self.name:
            data['name'] = self.name
        if self.function_call:
            data['function_call'] = self.function_call
        if self.tool_calls:
            data['tool_calls'] = self.tool_calls
        return data


@dataclass
class ChatRequest:
    """聊天请求"""
    model: str
    messages: List[ChatMessage]
    stream: bool = False
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    top_p: Optional[float] = None
    frequency_penalty: Optional[float] = None
    presence_penalty: Optional[float] = None
    stop: Optional[List[str]] = None
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = {
            'model': self.model,
            'messages': [msg.to_dict() for msg in self.messages],
            'stream': self.stream
        }
        
        optional_fields = [
            'temperature', 'max_tokens', 'top_p', 
            'frequency_penalty', 'presence_penalty', 
            'stop', 'tools', 'tool_choice'
        ]
        
        for field in optional_fields:
            value = getattr(self, field)
            if value is not None:
                data[field] = value
        
        return data


@dataclass
class ChatResponse:
    """聊天响应"""
    id: str
    model: str
    choices: List[Dict[str, Any]]
    usage: Dict[str, int]
    created: int
    system_fingerprint: Optional[str] = None
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ChatResponse':
        """从字典创建"""
        return cls(
            id=data['id'],
            model=data['model'],
            choices=data['choices'],
            usage=data['usage'],
            created=data['created'],
            system_fingerprint=data.get('system_fingerprint')
        )


@dataclass
class StreamingChatResponse:
    """流式聊天响应"""
    id: str
    model: str
    choices: List[Dict[str, Any]]
    created: int
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'StreamingChatResponse':
        """从字典创建"""
        return cls(
            id=data['id'],
            model=data['model'],
            choices=data['choices'],
            created=data['created']
        )


class AsyncAIClient:
    """异步 AI 客户端"""
    
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.session = None
    
    async def __aenter__(self):
        import aiohttp
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def chat_completion(self, request: ChatRequest) -> ChatResponse:
        """异步聊天补全"""
        if not self.session:
            raise RuntimeError("请使用 async with 上下文管理器")
        
        url = f"{self.base_url}/v1/chat/completions"
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
        
        async with self.session.post(url, headers=headers, 
                                   json=request.to_dict()) as response:
            data = await response.json()
            return ChatResponse.from_dict(data)
    
    async def chat_completion_stream(self, request: ChatRequest):
        """异步流式聊天补全"""
        if not self.session:
            raise RuntimeError("请使用 async with 上下文管理器")
        
        url = f"{self.base_url}/v1/chat/completions"
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
            'Accept': 'text/event-stream'
        }
        
        request.stream = True
        request_dict = request.to_dict()
        
        async with self.session.post(url, headers=headers, 
                                   json=request_dict) as response:
            async for line in response.content:
                if line:
                    yield line.decode('utf-8')


class GraphQLSchema:
    """GraphQL 模式定义"""
    
    type_defs = """
    type Query {
        models: [Model!]!
        model(id: ID!): Model
        user(id: ID!): User
        apiKeys(userId: ID!): [APIKey!]!
        usage(userId: ID!, startDate: String, endDate: String): [UsageRecord!]!
    }
    
    type Mutation {
        createUser(input: UserInput!): User!
        updateUser(id: ID!, input: UserInput!): User!
        createAPIKey(input: APIKeyInput!): APIKey!
        deleteAPIKey(id: ID!): Boolean!
        createChatCompletion(input: ChatInput!): ChatResponse!
    }
    
    type Subscription {
        chatMessage(userId: ID!): ChatMessage!
    }
    
    type Model {
        id: ID!
        name: String!
        provider: String!
        contextLength: Int!
        maxTokens: Int!
        supportsStreaming: Boolean!
        supportsFunctionCalling: Boolean!
        supportsVision: Boolean!
        pricing: Pricing!
    }
    
    type Pricing {
        input: Float!
        output: Float!
        currency: String!
    }
    
    type User {
        id: ID!
        username: String!
        email: String
        balance: Float!
        isAdmin: Boolean!
        createdAt: String!
        updatedAt: String!
    }
    
    type APIKey {
        id: ID!
        name: String!
        key: String!
        prefix: String!
        isActive: Boolean!
        allowedModels: [String!]!
        createdAt: String!
        lastUsedAt: String
    }
    
    type UsageRecord {
        id: ID!
        model: String!
        promptTokens: Int!
        completionTokens: Int!
        totalTokens: Int!
        cost: Float!
        createdAt: String!
    }
    
    type ChatResponse {
        id: ID!
        model: String!
        choices: [Choice!]!
        usage: Usage!
        created: Int!
    }
    
    type Choice {
        index: Int!
        message: Message!
        finishReason: String
    }
    
    type Message {
        role: String!
        content: String!
    }
    
    type Usage {
        promptTokens: Int!
        completionTokens: Int!
        totalTokens: Int!
    }
    
    input UserInput {
        username: String!
        password: String!
        email: String
    }
    
    input APIKeyInput {
        name: String!
        allowedModels: [String!]
    }
    
    input ChatInput {
        model: String!
        messages: [MessageInput!]!
        stream: Boolean = false
        temperature: Float
        maxTokens: Int
    }
    
    input MessageInput {
        role: String!
        content: String!
    }
    """
    
    @staticmethod
    def generate_typescript_definitions() -> str:
        """生成 TypeScript 类型定义"""
        return """
// TypeScript 类型定义
export enum ModelProvider {
    OpenAI = "openai",
    Anthropic = "anthropic",
    Google = "google",
    DeepSeek = "deepseek",
    Meta = "meta",
    Mistral = "mistral",
    Alibaba = "alibaba"
}

export interface ModelInfo {
    id: string;
    name: string;
    provider: ModelProvider;
    contextLength: number;
    maxTokens: number;
    supportsStreaming: boolean;
    supportsFunctionCalling: boolean;
    supportsVision: boolean;
    isMultimodal: boolean;
    pricingInput: number;
    pricingOutput: number;
}

export interface ChatMessage {
    role: 'system' | 'user' | 'assistant';
    content: string;
    name?: string;
    function_call?: {
        name: string;
        arguments: string;
    };
    tool_calls?: Array<{
        id: string;
        type: 'function';
        function: {
            name: string;
            arguments: string;
        };
    }>;
}

export interface ChatRequest {
    model: string;
    messages: ChatMessage[];
    stream?: boolean;
    temperature?: number;
    max_tokens?: number;
    top_p?: number;
    frequency_penalty?: number;
    presence_penalty?: number;
    stop?: string[];
    tools?: Array<{
        type: 'function';
        function: {
            name: string;
            description?: string;
            parameters: Record<string, any>;
        };
    }>;
    tool_choice?: 'none' | 'auto' | { type: 'function'; function: { name: string } };
}

export interface ChatResponse {
    id: string;
    model: string;
    choices: Array<{
        index: number;
        message: ChatMessage;
        finish_reason: string | null;
    }>;
    usage: {
        prompt_tokens: number;
        completion_tokens: number;
        total_tokens: number;
    };
    created: number;
    system_fingerprint?: string;
}

export interface StreamingChatResponse {
    id: string;
    model: string;
    choices: Array<{
        index: number;
        delta: {
            role?: string;
            content?: string;
            function_call?: {
                name?: string;
                arguments?: string;
            };
            tool_calls?: Array<{
                index: number;
                id?: string;
                type?: 'function';
                function?: {
                    name?: string;
                    arguments?: string;
                };
            }>;
        };
        finish_reason: string | null;
    }>;
    created: number;
}

export interface User {
    id: number;
    username: string;
    email: string | null;
    balance: number;
    isAdmin: boolean;
    createdAt: string;
    updatedAt: string;
}

export interface APIKey {
    id: number;
    name: string;
    key: string;
    prefix: string;
    isActive: boolean;
    allowedModels: string[];
    createdAt: string;
    lastUsedAt: string | null;
}

export interface UsageRecord {
    id: number;
    model: string;
    promptTokens: number;
    completionTokens: number;
    totalTokens: number;
    cost: number;
    createdAt: string;
}

// GraphQL 类型
export type {
    Query,
    Mutation,
    Subscription,
    Model,
    Pricing,
    User as GQLUser,
    APIKey as GQLAPIKey,
    UsageRecord as GQLUsageRecord,
    ChatResponse as GQLChatResponse
} from './generated/graphql';
"""


class WebSocketManager:
    """WebSocket 管理器"""
    
    def __init__(self):
        self.connections: Dict[str, List] = {}
    
    async def connect(self, websocket, user_id: str):
        """连接 WebSocket"""
        if user_id not in self.connections:
            self.connections[user_id] = []
        self.connections[user_id].append(websocket)
    
    async def disconnect(self, websocket, user_id: str):
        """断开 WebSocket"""
        if user_id in self.connections:
            self.connections[user_id].remove(websocket)
            if not self.connections[user_id]:
                del self.connections[user_id]
    
    async def send_to_user(self, user_id: str, message: Dict[str, Any]):
        """发送消息给用户"""
        if user_id in self.connections:
            for websocket in self.connections[user_id]:
                await websocket.send_json(message)
    
    async def broadcast(self, message: Dict[str, Any], exclude_users: List[str] = None):
        """广播消息"""
        exclude_users = exclude_users or []
        for user_id, connections in self.connections.items():
            if user_id not in exclude_users:
                for websocket in connections:
                    await websocket.send_json(message)


class EventEmitter:
    """事件发射器"""
    
    def __init__(self):
        self.listeners: Dict[str, List] = {}
    
    def on(self, event: str, callback):
        """监听事件"""
        if event not in self.listeners:
            self.listeners[event] = []
        self.listeners[event].append(callback)
    
    def emit(self, event: str, *args, **kwargs):
        """触发事件"""
        if event in self.listeners:
            for callback in self.listeners[event]:
                callback(*args, **kwargs)
    
    def off(self, event: str, callback=None):
        """移除事件监听"""
        if event in self.listeners:
            if callback:
                self.listeners[event].remove(callback)
            else:
                del self.listeners[event]
