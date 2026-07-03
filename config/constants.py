# AI 模型定价配置（单位：分/1K tokens）

PRICING = {
    # OpenAI
    "gpt-4o": {"input": 15, "output": 60},
    "gpt-4o-mini": {"input": 1, "output": 4},
    "gpt-4.1": {"input": 2, "output": 8},
    "gpt-4.1-mini": {"input": 1, "output": 4},
    "o4-mini": {"input": 2, "output": 8},
    "o3": {"input": 10, "output": 40},
    "o3-mini": {"input": 2, "output": 8},
    
    # Anthropic
    "claude-3-5-sonnet-20241022": {"input": 20, "output": 100},
    "claude-3-opus-20240229": {"input": 100, "output": 500},
    "claude-opus-4-20250514": {"input": 15, "output": 75},
    "claude-3-5-haiku-20241022": {"input": 1, "output": 5},
    
    # Google
    "gemini-2.0-flash": {"input": 1, "output": 3},
    "gemini-1.5-pro": {"input": 2, "output": 8},
    "gemini-2.5-pro": {"input": 2, "output": 10},
    "gemini-2.5-flash": {"input": 1, "output": 2},
    "gemini-2.0-flash-lite": {"input": 1, "output": 1},
    
    # DeepSeek
    "deepseek-v3-0324": {"input": 1, "output": 2},
    "deepseek-r1": {"input": 1, "output": 2},
    
    # Meta
    "llama-4-maverick": {"input": 2, "output": 6},
    "llama-4-scout": {"input": 1, "output": 3},
    "llama-3.3-70b": {"input": 1, "output": 3},
    
    # Mistral
    "mistral-large": {"input": 4, "output": 12},
    "mistral-small": {"input": 1, "output": 3},
    "mixtral-8x22b": {"input": 2, "output": 6},
    "codestral": {"input": 2, "output": 6},
    
    # Alibaba
    "qwen-max": {"input": 2, "output": 6},
    "qwen-plus": {"input": 1, "output": 3},
    "qwen-turbo": {"input": 1, "output": 2},
    
    # Other
    "command-r-plus": {"input": 3, "output": 15},
    "jamba-1.5-large": {"input": 2, "output": 8},
    "dbrx-instruct": {"input": 2, "output": 8},
}

# 默认定价
DEFAULT_PRICING = {"input": 1, "output": 2}

# 最低余额阈值（分）
MIN_BALANCE_THRESHOLD = 1

# API 限流配置
RATE_LIMIT_WINDOW = 60  # 窗口时间（秒）
RATE_LIMIT_MAX = 60     # 每窗口最大请求数

# 熔断器配置
RETRY_MAX = 2           # 最大重试次数
RETRY_DELAYS = [1, 2]   # 重试间隔（秒）
BREAKER_THRESHOLD = 3   # 连续失败次数触发熔断
BREAKER_TIMEOUT = 300   # 熔断持续时间（秒）
