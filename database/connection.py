"""
数据库连接管理（支持延迟初始化 - 修复版）
"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:123456@127.0.0.1:5432/drone_mission_db"
)

# 全局引擎和会话工厂
_engine = None
_AsyncSessionLocal = None
_initialized = False


def _init_engine():
    """初始化数据库引擎（内部方法）"""
    global _engine, _AsyncSessionLocal, _initialized

    if _initialized:
        return _engine, _AsyncSessionLocal

    print("[Database] 🔥 延迟初始化数据库连接池...")

    _engine = create_async_engine(
        DATABASE_URL,
        echo=False,
        future=True,
        pool_pre_ping=True,
        pool_size=20,
        max_overflow=40
    )

    _AsyncSessionLocal = sessionmaker(
        _engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False
    )

    _initialized = True
    print("[Database] ✅ 数据库连接池已初始化")

    return _engine, _AsyncSessionLocal


def get_async_session_local():
    """获取 AsyncSessionLocal（确保已初始化）"""
    engine, session_local = _init_engine()
    return session_local


async def get_session() -> AsyncSession:
    """获取数据库会话"""
    SessionLocal = get_async_session_local()
    async with SessionLocal() as session:
        yield session


async def init_database():
    """初始化数据库表"""
    engine, _ = _init_engine()
    from database.models import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_database():
    """关闭数据库连接"""
    global _engine, _AsyncSessionLocal, _initialized
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _AsyncSessionLocal = None
        _initialized = False
        print("[Database] ✅ 数据库连接池已关闭")
# ✅ 对外统一导出对象和方法
engine, _AsyncSessionLocal = _init_engine()
AsyncSessionLocal = _AsyncSessionLocal  # 提供给外部导入使用（兼容旧代码）

