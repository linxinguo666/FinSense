import logging

from app.core.config import settings
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

logger = logging.getLogger(__name__)

# 配置异步数据库引擎，增加连接池设置
engine = create_async_engine(
    settings.database_url,
    echo=True,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=1800,
    # 添加这些参数来改善测试环境的兼容性
    connect_args={
        "server_settings": {
            "application_name": "finsense_backend",
        }
    },
)

async_session = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=True,
    autocommit=False,
)

# 同步引擎和会话工厂的延迟初始化
_sync_engine = None
_SessionLocal = None


def get_sync_database_url(async_url: str) -> str:
    """将异步数据库URL转换为同步URL"""
    # 移除异步驱动程序部分
    if "+asyncpg" in async_url:
        return async_url.replace("+asyncpg", "")
    elif "+aiomysql" in async_url:
        return async_url.replace("+aiomysql", "")
    elif "+aiosqlite" in async_url:
        return async_url.replace("+aiosqlite", "")
    else:
        # 如果没有异步驱动程序标识，直接返回原URL
        return async_url


def get_sync_engine():
    """获取同步数据库引擎，延迟初始化"""
    global _sync_engine
    if _sync_engine is None:
        try:
            from sqlalchemy import create_engine

            sync_database_url = get_sync_database_url(settings.database_url)

            _sync_engine = create_engine(
                sync_database_url,
                echo=True,
                pool_size=5,
                max_overflow=10,
                pool_pre_ping=True,
                pool_recycle=1800,
                connect_args={
                    "application_name": "finsense_backend_sync",
                },
            )
            logger.info("同步数据库引擎初始化成功")
        except ImportError as e:
            logger.warning(f"无法创建同步数据库引擎，缺少依赖: {e}")
            logger.warning("同步数据库功能将不可用，请安装 psycopg2-binary")
            _sync_engine = False  # 标记为不可用
        except Exception as e:
            logger.error(f"创建同步数据库引擎失败: {e}")
            _sync_engine = False
    return _sync_engine if _sync_engine is not False else None


def get_SessionLocal():
    """获取同步会话工厂，延迟初始化"""
    global _SessionLocal
    if _SessionLocal is None:
        sync_engine = get_sync_engine()
        if sync_engine is not None:
            try:
                from sqlalchemy.orm import sessionmaker

                _SessionLocal = sessionmaker(
                    sync_engine,
                    expire_on_commit=False,
                    autoflush=True,
                    autocommit=False,
                )
                logger.info("同步会话工厂初始化成功")
            except Exception as e:
                logger.error(f"创建同步会话工厂失败: {e}")
                _SessionLocal = False
        else:
            _SessionLocal = False
    return _SessionLocal if _SessionLocal is not False else None


class SessionLocalProxy:
    """SessionLocal的代理类，实现延迟初始化"""

    def __call__(self, *args, **kwargs):
        session_local = get_SessionLocal()
        if session_local is None:
            raise RuntimeError(
                "同步数据库会话不可用。请安装 psycopg2-binary: pip install psycopg2-binary"
            )
        return session_local(*args, **kwargs)

    def __getattr__(self, name):
        session_local = get_SessionLocal()
        if session_local is None:
            raise RuntimeError(
                "同步数据库会话不可用。请安装 psycopg2-binary: pip install psycopg2-binary"
            )
        return getattr(session_local, name)


# 创建SessionLocal代理实例
SessionLocal = SessionLocalProxy()


async def get_db():
    async with async_session() as session:
        try:
            yield session
        except Exception as e:
            await session.rollback()
            raise
        finally:
            await session.close()
