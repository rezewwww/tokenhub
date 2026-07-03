"""现代化应用入口"""
import asyncio
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import logging
from typing import Optional
from contextlib import asynccontextmanager

from src.core.modern import (
    AsyncAIClient, ChatRequest, ChatMessage, ModelProvider,
    GraphQLSchema, WebSocketManager, EventEmitter
)
from config.settings import settings
from config.performance import OPTIMIZATION_FLAGS, COMPRESSION_CONFIG
from src.utils.performance import metrics_collector

# 配置日志
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 全局实例
websocket_manager = WebSocketManager()
event_emitter = EventEmitter()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    logger.info("启动 TokenHub 现代化应用...")
    
    # 初始化连接池等资源
    app.state.ai_client = AsyncAIClient(
        base_url=settings.OPENAI_BASE_URL,
        api_key=settings.OPENAI_API_KEY
    )
    
    # 启动性能监控
    if OPTIMIZATION_FLAGS.get("monitoring", False):
        logger.info("启动性能监控...")
    
    yield
    
    # 关闭时
    logger.info("关闭 TokenHub 现代化应用...")
    
    # 清理资源
    if hasattr(app.state, 'ai_client'):
        await app.state.ai_client.__aexit__(None, None, None)


# 创建 FastAPI 应用
app = FastAPI(
    title="TokenHub API",
    description="现代化 AI API 中转站",
    version="2.0.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan
)

# 中间件
if COMPRESSION_CONFIG["enabled"]:
    app.add_middleware(GZipMiddleware, minimum_size=COMPRESSION_CONFIG["min_size"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.ALLOWED_HOSTS
)

# 挂载静态文件
app.mount("/static", StaticFiles(directory="static"), name="static")


# 事件处理器
@event_emitter.on("chat_completion")
def handle_chat_completion(data):
    """处理聊天完成事件"""
    logger.info(f"聊天完成: {data.get('model')}, 用户: {data.get('user_id')}")


@event_emitter.on("error")
def handle_error(error):
    """处理错误事件"""
    logger.error(f"应用错误: {error}")


# 中间件
@app.middleware("http")
async def add_process_time_header(request, call_next):
    """添加处理时间头"""
    import time
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    
    # 记录指标
    metrics_collector.record_request(process_time)
    
    return response


# 路由
@app.get("/")
async def root():
    """根路由"""
    return {
        "name": "TokenHub",
        "version": "2.0.0",
        "description": "现代化 AI API 中转站",
        "docs": "/docs",
        "health": "/health",
        "metrics": "/metrics"
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "timestamp": asyncio.get_event_loop().time(),
        "version": "2.0.0"
    }


@app.get("/metrics")
async def get_metrics():
    """获取性能指标"""
    return metrics_collector.get_metrics()


@app.get("/models")
async def get_models():
    """获取可用模型列表"""
    models = [
        {
            "id": "gpt-4-turbo",
            "name": "GPT-4 Turbo",
            "provider": "openai",
            "context_length": 128000,
            "max_tokens": 4096,
            "supports_vision": True
        },
        {
            "id": "claude-3-opus",
            "name": "Claude 3 Opus",
            "provider": "anthropic",
            "context_length": 200000,
            "max_tokens": 4096,
            "supports_vision": True
        },
        {
            "id": "gemini-pro",
            "name": "Gemini Pro",
            "provider": "google",
            "context_length": 32768,
            "max_tokens": 2048,
            "supports_vision": False
        }
    ]
    return models


@app.post("/v1/chat/completions")
async def chat_completion(request: dict):
    """聊天补全（兼容 OpenAI 格式）"""
    try:
        # 验证请求
        if "model" not in request or "messages" not in request:
            raise HTTPException(status_code=400, detail="缺少必要参数")
        
        # 创建聊天请求
        messages = [
            ChatMessage(role=msg["role"], content=msg["content"])
            for msg in request["messages"]
        ]
        
        chat_request = ChatRequest(
            model=request["model"],
            messages=messages,
            stream=request.get("stream", False),
            temperature=request.get("temperature"),
            max_tokens=request.get("max_tokens")
        )
        
        # 调用 AI 客户端
        async with app.state.ai_client as client:
            if chat_request.stream:
                # 流式响应
                from fastapi.responses import StreamingResponse
                
                async def stream_generator():
                    async for chunk in client.chat_completion_stream(chat_request):
                        yield f"data: {chunk}\n\n"
                
                return StreamingResponse(
                    stream_generator(),
                    media_type="text/event-stream"
                )
            else:
                # 普通响应
                response = await client.chat_completion(chat_request)
                
                # 触发事件
                event_emitter.emit("chat_completion", {
                    "model": request["model"],
                    "user_id": "anonymous",  # 实际应从认证获取
                    "tokens": response.usage["total_tokens"]
                })
                
                return response.to_dict()
    
    except Exception as e:
        logger.error(f"聊天补全错误: {e}")
        event_emitter.emit("error", str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 端点"""
    await websocket.accept()
    user_id = "anonymous"  # 实际应从认证获取
    
    try:
        await websocket_manager.connect(websocket, user_id)
        
        while True:
            data = await websocket.receive_json()
            
            # 处理不同类型的消息
            message_type = data.get("type")
            
            if message_type == "chat":
                # 处理聊天消息
                await handle_websocket_chat(user_id, data, websocket)
            elif message_type == "ping":
                # 心跳
                await websocket.send_json({"type": "pong", "timestamp": asyncio.get_event_loop().time()})
            else:
                await websocket.send_json({
                    "type": "error",
                    "message": f"未知消息类型: {message_type}"
                })
    
    except WebSocketDisconnect:
        await websocket_manager.disconnect(websocket, user_id)
    except Exception as e:
        logger.error(f"WebSocket 错误: {e}")
        await websocket.send_json({
            "type": "error",
            "message": str(e)
        })
        await websocket_manager.disconnect(websocket, user_id)


async def handle_websocket_chat(user_id: str, data: dict, websocket: WebSocket):
    """处理 WebSocket 聊天"""
    try:
        messages = data.get("messages", [])
        model = data.get("model", "gpt-3.5-turbo")
        
        # 创建聊天请求
        chat_messages = [
            ChatMessage(role=msg["role"], content=msg["content"])
            for msg in messages
        ]
        
        chat_request = ChatRequest(
            model=model,
            messages=chat_messages,
            stream=True
        )
        
        # 发送开始消息
        await websocket.send_json({
            "type": "chat_start",
            "message_id": data.get("message_id")
        })
        
        # 流式响应
        async with app.state.ai_client as client:
            full_response = ""
            async for chunk in client.chat_completion_stream(chat_request):
                # 解析 chunk
                if chunk.startswith("data: "):
                    chunk_data = chunk[6:]
                    if chunk_data.strip() == "[DONE]":
                        break
                    
                    try:
                        import json
                        chunk_json = json.loads(chunk_data)
                        if "choices" in chunk_json and chunk_json["choices"]:
                            delta = chunk_json["choices"][0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                full_response += content
                                
                                await websocket.send_json({
                                    "type": "chat_chunk",
                                    "content": content,
                                    "message_id": data.get("message_id")
                                })
                    except json.JSONDecodeError:
                        continue
        
        # 发送完成消息
        await websocket.send_json({
            "type": "chat_complete",
            "full_response": full_response,
            "message_id": data.get("message_id")
        })
        
        # 触发事件
        event_emitter.emit("chat_completion", {
            "model": model,
            "user_id": user_id,
            "message_count": len(messages)
        })
    
    except Exception as e:
        logger.error(f"WebSocket 聊天错误: {e}")
        await websocket.send_json({
            "type": "chat_error",
            "message": str(e),
            "message_id": data.get("message_id")
        })


# GraphQL 端点
from strawberry.fastapi import GraphQLRouter
import strawberry

# 定义 GraphQL 类型
@strawberry.type
class Model:
    id: str
    name: str
    provider: str
    context_length: int
    max_tokens: int


@strawberry.type
class Query:
    @strawberry.field
    def models(self) -> list[Model]:
        return [
            Model(
                id="gpt-4-turbo",
                name="GPT-4 Turbo",
                provider="openai",
                context_length=128000,
                max_tokens=4096
            )
        ]


schema = strawberry.Schema(query=Query)
graphql_app = GraphQLRouter(schema)

app.include_router(graphql_app, prefix="/graphql")


# 错误处理器
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """HTTP 异常处理器"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "code": exc.status_code,
            "timestamp": asyncio.get_event_loop().time()
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """通用异常处理器"""
    logger.error(f"未处理异常: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "服务器内部错误",
            "code": 500,
            "timestamp": asyncio.get_event_loop().time()
        }
    )


if __name__ == "__main__":
    uvicorn.run(
        "app_modern:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        workers=settings.WORKERS if not settings.DEBUG else 1
    )
