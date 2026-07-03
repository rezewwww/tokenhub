import os
from pathlib import Path
from typing import Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent.parent

class Settings:
    # 基础配置
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", 5000))
    
    # 数据库配置
    DB_TYPE: str = os.getenv("DB_TYPE", "sqlite").lower()
    DATABASE_URL: Optional[str] = os.getenv("DATABASE_URL")
    
    # 数据库连接参数（PostgreSQL）
    DB_HOST: str = os.getenv("DB_HOST", "localhost")
    DB_PORT: int = int(os.getenv("DB_PORT", 5432))
    DB_NAME: str = os.getenv("DB_NAME", "tokenhub")
    DB_USER: str = os.getenv("DB_USER", "postgres")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")
    
    # SQLite 路径
    SQLITE_PATH: Path = BASE_DIR / "data" / "tokenhub.db"
    
    # AI API Keys
    OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY")
    ANTHROPIC_API_KEY: Optional[str] = os.getenv("ANTHROPIC_API_KEY")
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")
    DEEPSEEK_API_KEY: Optional[str] = os.getenv("DEEPSEEK_API_KEY")
    
    # 支付宝配置
    ALIPAY_APP_ID: Optional[str] = os.getenv("ALIPAY_APP_ID")
    ALIPAY_PRIVATE_KEY: Optional[str] = os.getenv("ALIPAY_PRIVATE_KEY")
    ALIPAY_PUBLIC_KEY: Optional[str] = os.getenv("ALIPAY_PUBLIC_KEY")
    ALIPAY_SANDBOX: bool = os.getenv("ALIPAY_SANDBOX", "false").lower() == "true"
    
    # 邮件配置
    SMTP_HOST: Optional[str] = os.getenv("SMTP_HOST")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", 587))
    SMTP_USER: Optional[str] = os.getenv("SMTP_USER")
    SMTP_PASSWORD: Optional[str] = os.getenv("SMTP_PASSWORD")
    SMTP_FROM: str = os.getenv("SMTP_FROM", "noreply@tokenhub.com")
    
    # 安全配置
    CORS_ORIGINS: List[str] = os.getenv("CORS_ALLOWED_ORIGINS", "*").split(",")
    RATE_LIMIT_ENABLED: bool = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"
    RATE_LIMIT_MAX_REQUESTS: int = int(os.getenv("RATE_LIMIT_MAX", 60))
    RATE_LIMIT_WINDOW_SECONDS: int = int(os.getenv("RATE_LIMIT_WINDOW", 60))
    
    # 文件存储
    UPLOAD_FOLDER: Path = BASE_DIR / "uploads"
    MAX_CONTENT_LENGTH: int = 16 * 1024 * 1024  # 16MB
    
    # 日志配置
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: Optional[Path] = BASE_DIR / "logs" / "tokenhub.log" if os.getenv("LOG_TO_FILE") else None
    
    @property
    def database_url(self) -> str:
        """获取数据库连接URL"""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        if self.DB_TYPE == "postgresql":
            return f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        return f"sqlite:///{self.SQLITE_PATH}"
    
    def validate(self):
        """验证配置"""
        if not self.SECRET_KEY or self.SECRET_KEY == "dev-secret-key-change-in-production":
            raise ValueError("SECRET_KEY 必须设置，且不能使用默认值")
        
        if self.DB_TYPE not in ["sqlite", "postgresql"]:
            raise ValueError(f"不支持的数据库类型: {self.DB_TYPE}")
        
        # 确保目录存在
        self.UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
        self.SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
        if self.LOG_FILE:
            self.LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

settings = Settings()
