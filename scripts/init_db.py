#!/usr/bin/env python3
"""
数据库初始化脚本
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import settings
from src.core.database import init_db

def main():
    """初始化数据库"""
    print("初始化数据库...")
    
    # 验证配置
    try:
        settings.validate()
    except ValueError as e:
        print(f"配置验证失败: {e}")
        sys.exit(1)
    
    # 创建数据目录
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    
    # 初始化数据库
    try:
        init_db()
        print("数据库初始化成功！")
        print(f"数据库文件: {settings.SQLITE_PATH}")
    except Exception as e:
        print(f"数据库初始化失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
