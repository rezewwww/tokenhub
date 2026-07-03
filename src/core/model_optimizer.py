"""AI 模型优化和推理加速"""
import time
import hashlib
import json
import asyncio
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass, field
from enum import Enum


class ModelType(Enum):
    TEXT = "text"
    VISION = "vision"
    AUDIO = "audio"
    MULTIMODAL = "multimodal"
    EMBEDDING = "embedding"


class ModelPrecision(Enum):
    FP32 = "fp32"
    FP16 = "fp16"
    BF16 = "bf16"
    INT8 = "int8"
    INT4 = "int4"


@dataclass
class ModelConfig:
    model_id: str
    model_type: ModelType
    precision: ModelPrecision = ModelPrecision.FP16
    max_length: int = 2048
    batch_size: int = 1
    device: str = "cpu"
    quantization: bool = False
    use_flash_attention: bool = True
    use_vllm: bool = False
    cache_config: Dict[str, Any] = field(default_factory=dict)

    @property
    def cache_key(self) -> str:
        config_str = json.dumps({
            "model_id": self.model_id,
            "precision": self.precision.value,
            "max_length": self.max_length,
            "quantization": self.quantization
        }, sort_keys=True)
        return hashlib.md5(config_str.encode()).hexdigest()


class ModelOptimizer:
    """模型优化器"""

    def __init__(self):
        self.loaded_models: Dict[str, Any] = {}
        self.model_cache: Dict[str, Any] = {}
        self.optimization_stats: Dict[str, Dict[str, Any]] = {}

    async def load_model(self, config: ModelConfig) -> Any:
        cache_key = config.cache_key
        if cache_key in self.model_cache:
            return self.model_cache[cache_key]

        model = self._create_model_proxy(config)
        model = await self._optimize_model(model, config)
        self.model_cache[cache_key] = model
        self.loaded_models[config.model_id] = model

        self.optimization_stats[config.model_id] = {
            "load_time": time.time(),
            "precision": config.precision.value,
            "device": config.device,
            "optimizations": self._get_applied_optimizations(config)
        }
        return model

    def _create_model_proxy(self, config: ModelConfig) -> Dict[str, Any]:
        return {
            "id": config.model_id,
            "type": config.model_type.value,
            "config": config,
            "loaded_at": time.time(),
            "inference_count": 0,
            "total_tokens": 0,
            "avg_latency": 0.0
        }

    async def _optimize_model(self, model: Dict, config: ModelConfig) -> Dict:
        optimizations = []
        if config.precision != ModelPrecision.FP32:
            optimizations.append(f"precision_{config.precision.value}")
        if config.quantization:
            optimizations.append("quantization")
        if config.use_flash_attention:
            optimizations.append("flash_attention")
        if config.use_vllm:
            optimizations.append("vllm_optimization")
        if config.batch_size > 1:
            optimizations.append(f"batch_size_{config.batch_size}")
        model["optimizations"] = optimizations
        return model

    def _get_applied_optimizations(self, config: ModelConfig) -> List[str]:
        optimizations = []
        if config.precision != ModelPrecision.FP32:
            optimizations.append(f"precision_{config.precision.value}")
        if config.quantization:
            optimizations.append("quantization")
        if config.use_flash_attention:
            optimizations.append("flash_attention")
        if config.use_vllm:
            optimizations.append("vllm")
        return optimizations

    async def inference(
        self, model_id: str, inputs: Union[str, List[str], Dict],
        config: Optional[ModelConfig] = None
    ) -> Dict[str, Any]:
        model = self.loaded_models.get(model_id)
        if not model:
            if not config:
                config = ModelConfig(model_id=model_id, model_type=ModelType.TEXT)
            model = await self.load_model(config)

        start_time = time.time()

        if isinstance(inputs, str):
            output = self._simulate_text_inference(inputs, model["config"])
        elif isinstance(inputs, list):
            output = [self._simulate_text_inference(t, model["config"]) for t in inputs]
        else:
            output = {"result": "simulated", "inputs": str(inputs)}

        latency = time.time() - start_time
        model["inference_count"] += 1
        model["total_tokens"] += self._estimate_tokens(inputs)
        model["avg_latency"] = 0.9 * model["avg_latency"] + 0.1 * latency

        return {
            "output": output,
            "latency_ms": latency * 1000,
            "model_id": model_id,
            "optimizations": model.get("optimizations", []),
            "stats": {
                "inference_count": model["inference_count"],
                "avg_latency_ms": model["avg_latency"] * 1000,
                "total_tokens": model["total_tokens"]
            }
        }

    def _simulate_text_inference(self, text: str, config: ModelConfig) -> str:
        return f"[{config.precision.value.upper()}] {text[:config.max_length]}"

    def _estimate_tokens(self, inputs: Any) -> int:
        if isinstance(inputs, str):
            return len(inputs.split())
        elif isinstance(inputs, list):
            return sum(len(t.split()) for t in inputs)
        return 50

    def get_model_stats(self, model_id: str) -> Optional[Dict]:
        model = self.loaded_models.get(model_id)
        if not model:
            return None
        return {
            "model_id": model_id,
            "loaded_at": model["loaded_at"],
            "inference_count": model["inference_count"],
            "total_tokens": model["total_tokens"],
            "avg_latency_ms": model["avg_latency"] * 1000,
            "optimizations": model.get("optimizations", [])
        }

    def unload_model(self, model_id: str):
        if model_id in self.loaded_models:
            del self.loaded_models[model_id]
        keys = [k for k, m in self.model_cache.items() if m.get("id") == model_id]
        for k in keys:
            del self.model_cache[k]

    def clear_cache(self):
        self.model_cache.clear()
        self.optimization_stats.clear()


class InferenceScheduler:
    """推理调度器"""

    def __init__(self, max_concurrent: int = 10):
        self.max_concurrent = max_concurrent
        self.current_tasks = 0
        self.queue: List[Dict[str, Any]] = []
        self._lock = asyncio.Lock()
        self.stats = {
            "total_requests": 0,
            "completed_requests": 0,
            "failed_requests": 0,
            "avg_queue_time": 0.0,
            "avg_inference_time": 0.0
        }

    async def schedule_inference(
        self, model_optimizer: ModelOptimizer, model_id: str,
        inputs: Any, priority: int = 0, timeout: int = 30
    ) -> Dict[str, Any]:
        request_id = hashlib.md5(f"{model_id}{time.time()}".encode()).hexdigest()[:8]

        async with self._lock:
            self.stats["total_requests"] += 1
            if self.current_tasks >= self.max_concurrent:
                self.queue.append({
                    "request_id": request_id, "model_id": model_id,
                    "inputs": inputs, "priority": priority,
                    "queued_at": time.time()
                })
                self.queue.sort(key=lambda x: x["priority"], reverse=True)
                return {
                    "status": "queued", "request_id": request_id,
                    "position": len(self.queue),
                    "estimated_wait": len(self.queue) * 0.5
                }

        self.current_tasks += 1
        start_time = time.time()

        try:
            result = await asyncio.wait_for(
                model_optimizer.inference(model_id, inputs),
                timeout=timeout
            )
            inference_time = time.time() - start_time

            async with self._lock:
                self.current_tasks -= 1
                self.stats["completed_requests"] += 1
                self.stats["avg_inference_time"] = (
                    0.9 * self.stats["avg_inference_time"] + 0.1 * inference_time
                )
                await self._process_next_in_queue(model_optimizer)

            result["scheduler_stats"] = {
                "queue_time": 0.0, "inference_time": inference_time,
                "total_time": inference_time
            }
            return result

        except asyncio.TimeoutError:
            async with self._lock:
                self.current_tasks -= 1
                self.stats["failed_requests"] += 1
            return {"status": "timeout", "request_id": request_id}
        except Exception as e:
            async with self._lock:
                self.current_tasks -= 1
                self.stats["failed_requests"] += 1
            return {"status": "error", "request_id": request_id, "error": str(e)}

    async def _process_next_in_queue(self, optimizer: ModelOptimizer):
        if not self.queue or self.current_tasks >= self.max_concurrent:
            return
        next_req = self.queue.pop(0)
        queue_time = time.time() - next_req["queued_at"]
        self.stats["avg_queue_time"] = (
            0.9 * self.stats["avg_queue_time"] + 0.1 * queue_time
        )
        asyncio.create_task(self._execute_queued(optimizer, next_req, queue_time))

    async def _execute_queued(self, optimizer, request, queue_time):
        self.current_tasks += 1
        start_time = time.time()
        try:
            result = await optimizer.inference(request["model_id"], request["inputs"])
            inference_time = time.time() - start_time
            async with self._lock:
                self.current_tasks -= 1
                self.stats["completed_requests"] += 1
                self.stats["avg_inference_time"] = (
                    0.9 * self.stats["avg_inference_time"] + 0.1 * inference_time
                )
            result["scheduler_stats"] = {
                "queue_time": queue_time, "inference_time": inference_time,
                "total_time": queue_time + inference_time
            }
        except Exception:
            async with self._lock:
                self.current_tasks -= 1
                self.stats["failed_requests"] += 1

    def get_scheduler_stats(self) -> Dict[str, Any]:
        return {
            **self.stats,
            "current_tasks": self.current_tasks,
            "queue_length": len(self.queue),
            "max_concurrent": self.max_concurrent
        }


# 全局实例
model_optimizer = ModelOptimizer()
inference_scheduler = InferenceScheduler()
