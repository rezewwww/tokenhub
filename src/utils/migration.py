"""数据库迁移和备份管理"""
import json
import time
import shutil
import subprocess
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import hashlib


class MigrationStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


@dataclass
class Migration:
    """数据库迁移"""
    version: str
    name: str
    description: str = ""
    up_sql: str = ""
    down_sql: str = ""
    checksum: str = ""
    status: MigrationStatus = MigrationStatus.PENDING
    applied_at: Optional[float] = None
    duration_ms: float = 0.0
    
    def calculate_checksum(self) -> str:
        """计算校验和"""
        content = f"{self.version}{self.name}{self.up_sql}{self.down_sql}"
        return hashlib.sha256(content.encode()).hexdigest()


class MigrationManager:
    """迁移管理器"""
    
    def __init__(self, db_url: str, migrations_dir: str):
        self.db_url = db_url
        self.migrations_dir = Path(migrations_dir)
        self.migrations: Dict[str, Migration] = {}
        self.history: List[Migration] = []
        self._load_migrations()
    
    def _load_migrations(self):
        """加载迁移文件"""
        if not self.migrations_dir.exists():
            return
        
        for file_path in sorted(self.migrations_dir.glob("*.json")):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                migration = Migration(**data)
                self.migrations[migration.version] = migration
            except Exception as e:
                print(f"Failed to load migration {file_path}: {e}")
    
    def create_migration(
        self,
        name: str,
        up_sql: str,
        down_sql: str,
        description: str = ""
    ) -> Migration:
        """创建新迁移"""
        # 生成版本号
        timestamp = int(time.time())
        version = f"v{timestamp}"
        
        migration = Migration(
            version=version,
            name=name,
            description=description,
            up_sql=up_sql,
            down_sql=down_sql
        )
        
        migration.checksum = migration.calculate_checksum()
        
        # 保存迁移文件
        file_path = self.migrations_dir / f"{version}_{name}.json"
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump({
                "version": migration.version,
                "name": migration.name,
                "description": migration.description,
                "up_sql": migration.up_sql,
                "down_sql": migration.down_sql,
                "checksum": migration.checksum,
                "status": migration.status.value
            }, f, indent=2, ensure_ascii=False)
        
        self.migrations[version] = migration
        return migration
    
    async def apply_migrations(self, target_version: str = None):
        """应用迁移"""
        pending = [
            m for m in self.migrations.values()
            if m.status == MigrationStatus.PENDING
        ]
        
        if target_version:
            pending = [m for m in pending if m.version <= target_version]
        
        # 按版本排序
        pending.sort(key=lambda m: m.version)
        
        applied = []
        for migration in pending:
            try:
                migration.status = MigrationStatus.RUNNING
                start_time = time.time()
                
                # 执行 SQL
                await self._execute_sql(migration.up_sql)
                
                migration.duration_ms = (time.time() - start_time) * 1000
                migration.applied_at = time.time()
                migration.status = MigrationStatus.COMPLETED
                applied.append(migration)
                
                # 更新文件
                self._update_migration_file(migration)
                
            except Exception as e:
                migration.status = MigrationStatus.FAILED
                print(f"Migration {migration.version} failed: {e}")
                raise
        
        self.history.extend(applied)
        return applied
    
    async def rollback_migration(self, version: str):
        """回滚迁移"""
        migration = self.migrations.get(version)
        if not migration:
            raise ValueError(f"Migration {version} not found")
        
        if migration.status != MigrationStatus.COMPLETED:
            raise ValueError(f"Migration {version} is not completed")
        
        try:
            start_time = time.time()
            
            # 执行回滚 SQL
            await self._execute_sql(migration.down_sql)
            
            # 还原状态
            migration.status = MigrationStatus.ROLLED_BACK
            migration.applied_at = None
            migration.duration_ms = 0.0
            
            # 更新文件
            self._update_migration_file(migration)
            
            return True
            
        except Exception as e:
            print(f"Rollback {version} failed: {e}")
            return False
    
    async def rollback_last(self, steps: int = 1):
        """回滚最近的迁移"""
        completed = [
            m for m in self.migrations.values()
            if m.status == MigrationStatus.COMPLETED
        ]
        completed.sort(key=lambda m: m.version, reverse=True)
        
        rolled_back = []
        for migration in completed[:steps]:
            if await self.rollback_migration(migration.version):
                rolled_back.append(migration)
        
        return rolled_back
    
    async def _execute_sql(self, sql: str):
        """执行 SQL（模拟）"""
        # 实际实现中应连接数据库并执行 SQL
        print(f"Executing SQL: {sql[:100]}...")
    
    def _update_migration_file(self, migration: Migration):
        """更新迁移文件"""
        file_path = self.migrations_dir / f"{migration.version}_{migration.name}.json"
        
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump({
                "version": migration.version,
                "name": migration.name,
                "description": migration.description,
                "up_sql": migration.up_sql,
                "down_sql": migration.down_sql,
                "checksum": migration.checksum,
                "status": migration.status.value
            }, f, indent=2, ensure_ascii=False)
    
    def get_status(self) -> Dict[str, Any]:
        """获取迁移状态"""
        completed = sum(
            1 for m in self.migrations.values()
            if m.status == MigrationStatus.COMPLETED
        )
        pending = sum(
            1 for m in self.migrations.values()
            if m.status == MigrationStatus.PENDING
        )
        failed = sum(
            1 for m in self.migrations.values()
            if m.status == MigrationStatus.FAILED
        )
        
        return {
            "total_migrations": len(self.migrations),
            "completed": completed,
            "pending": pending,
            "failed": failed,
            "latest_version": max(self.migrations.keys()) if self.migrations else None,
            "migrations": {
                version: {
                    "name": m.name,
                    "status": m.status.value,
                    "applied_at": m.applied_at,
                    "duration_ms": m.duration_ms
                }
                for version, m in sorted(self.migrations.items())
            }
        }


class BackupManager:
    """备份管理器"""
    
    def __init__(self, backup_dir: str):
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.backup_list: List[Dict[str, Any]] = []
        self.max_backups = 10
    
    def create_backup(
        self,
        source: str,
        backup_type: str = "full",
        description: str = "")
>"
        ) -> Dict[str, Any]:
        """创建备份"""
        source_path = Path(source)
        if not source_path.exists():
            raise ValueError(f"Source {source} does not exist")
        
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        backup_filename = f"{backup_type}_{source_path.name}_{timestamp}.zip"
        backup_path = self.backup_dir / backup_filename
        
        # 创建备份
        shutil.make_archive(
            str(backup_path.with_suffix("")),
            "zip",
            source
        )
        
        size = backup_path.stat().st_size
        
        backup_info = {
            "filename": backup_filename,
            "source": source,
            "type": backup_type,
            "description": description,
            "created_at": time.time(),
            "size": size,
            "path": str(backup_path)
        }
        
        self.backup_list.append(backup_info)
        
        # 清理旧备份
        self._cleanup_old_backups(backup_type)
        
        return backup_info
    
    def list_backups(self, backup_type: str = None) -> List[Dict[str, Any]]:
        """列出备份"""
        backups = []
        for file_path in self.backup_dir.glob("*.zip"):
            backup_info = {
                "filename": file_path.name,
                "size": file_path.stat().st_size,
                "created_at": file_path.stat().st_mtime,
                "path": str(file_path)
            }
            
            if backup_type and backup_type not in file_path.name:
                continue
            
            backups.append(backup_info)
        
        backups.sort(key=lambda b: b["created_at"], reverse=True)
        return backups
    
    def restore_backup(
        self,
        backup_filename: str,
        target: str
    ) -> bool:
        """恢复备份"""
        backup_path = self.backup_dir / backup_filename
        if not backup_path.exists():
            raise ValueError(f"Backup {backup_filename} not found")
        
        target_path = Path(target)
        
        # 先备份当前状态
        if target_path.exists():
            self.create_backup(
                str(target_path),
                "pre_restore",
                f"Pre-restore backup for {backup_filename}"
            )
        
        # 恢复备份
        shutil.unpack_archive(
            str(backup_path),
            str(target_path),
            "zip"
        )
        
        return True
    
    def delete_backup(self, backup_filename: str) -> bool:
        """删除备份"""
        backup_path = self.backup_dir / backup_filename
        if backup_path.exists():
            backup_path.unlink()
            return True
        return False
    
    def _cleanup_old_backups(self, backup_type: str):
        """清理旧备份"""
        type_backups = [
            b for b in self.backup_list
            if b["type"] == backup_type
        ]
        
        if len(type_backups) > self.max_backups:
            # 按创建时间排序
            type_backups.sort(key=lambda b: b["created_at"])
            
            # 删除最旧的
            for backup in type_backups[:len(type_backups) - self.max_backups]:
                backup_path = Path(backup["path"])
                if backup_path.exists():
                    backup_path.unlink()
    
    def get_backup_stats(self) -> Dict[str, Any]:
        """获取备份统计"""
        backups = self.list_backups()
        total_size = sum(b["size"] for b in backups)
        
        backup_types = {}
        for backup in self.backup_list:
            btype = backup["type"]
            if btype not in backup_types:
                backup_types[btype] = 0
            backup_types[btype] += 1
        
        return {
            "total_backups": len(backups),
            "total_size_mb": round(total_size / 1024 / 1024, 2),
            "by_type": backup_types,
            "oldest_backup": backups[-1] if backups else None,
            "newest_backup": backups[0] if backups else None
        }


# 初始化
import os
base_dir = Path(__file__).parent.parent.parent
migration_manager = MigrationManager(
    db_url="postgresql://localhost:5432/tokenhub",
    migrations_dir=str(base_dir / "migrations")
)
backup_manager = BackupManager(
    backup_dir=str(base_dir / "backups")
)
