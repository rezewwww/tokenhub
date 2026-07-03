"""数据库迁移配置"""
import os
from pathlib import Path

# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent

# Alembic 配置
ALEMBIC_CONFIG = {
    "script_location": str(BASE_DIR / "migrations"),
    "sqlalchemy.url": os.getenv("DATABASE_URL", ""),
    "version_locations": [str(BASE_DIR / "migrations" / "versions")],
    "file_template": "%%(year)d_%%(month).2d_%%(day).2d_%%(hour).2d%%(minute).2d_%%(rev)s_%%(slug)s",
}

# 迁移策略
MIGRATION_STRATEGY = {
    "auto_generate": os.getenv("AUTO_GENERATE_MIGRATIONS", "true").lower() == "true",
    "transactional_ddl": os.getenv("TRANSACTIONAL_DDL", "true").lower() == "true",
    "render_as_batch": os.getenv("RENDER_AS_BATCH", "true").lower() == "true",
    "compare_type": os.getenv("COMPARE_TYPE", "true").lower() == "true",
    "compare_server_default": os.getenv("COMPARE_SERVER_DEFAULT", "true").lower() == "true",
}

# 数据库版本控制
DATABASE_VERSIONING = {
    "enabled": os.getenv("DATABASE_VERSIONING", "true").lower() == "true",
    "version_table": "alembic_version",
    "create_missing_tables": True,
}

# 回滚配置
ROLLBACK_CONFIG = {
    "max_rollback_versions": int(os.getenv("MAX_ROLLBACK_VERSIONS", 10)),
    "keep_rollback_files": os.getenv("KEEP_ROLLBACK_FILES", "true").lower() == "true",
}

# 迁移脚本模板
MIGRATION_TEMPLATE = '''"""
${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

"""
from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

# revision identifiers, used by Alembic.
revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade():
    ${upgrades if upgrades else "pass"}


def downgrade():
    ${downgrades if downgrades else "pass"}
'''

# 数据库类型映射
DATABASE_TYPE_MAPPING = {
    "postgresql": {
        "dialect": "postgresql",
        "driver": "psycopg2",
        "async_driver": "asyncpg",
    },
    "sqlite": {
        "dialect": "sqlite",
        "driver": "pysqlite",
        "async_driver": "aiosqlite",
    },
    "mysql": {
        "dialect": "mysql",
        "driver": "pymysql",
        "async_driver": "aiomysql",
    },
}
