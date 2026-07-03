"""数据库连接和初始化"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data.db")
DB_TYPE = os.getenv("DB_TYPE", "sqlite").lower()


def get_db():
    """获取数据库连接"""
    if DB_TYPE == "postgresql":
        import psycopg2
        import psycopg2.extras
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", 5432)),
            dbname=os.getenv("DB_NAME", "tokenhub"),
            user=os.getenv("DB_USER", "postgres"),
            password=os.getenv("DB_PASSWORD", ""),
        )
        conn.cursor_factory = psycopg2.extras.RealDictCursor
        return conn
    # SQLite
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """初始化数据库"""
    # 延迟导入避免循环依赖
    from models import init_db as models_init_db
    models_init_db()
