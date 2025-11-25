"""
数据库初始化脚本
用于创建 pgvector 扩展、数据库表和索引
"""

import asyncio

from app.core.config import settings
from app.db.base import Base

# Import all models to ensure they are registered with SQLAlchemy
from app.models.account import Account  # noqa
from app.models.chat import ChatMessage, ChatSession, SessionMode  # noqa
from app.models.document import DocumentChunk  # noqa
from app.models.document import Document, DocumentFormula, DocumentImage, DocumentTable
from app.models.file_upload import FileUpload, MessageFile  # noqa
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


async def init_database():
    """初始化数据库，创建扩展、表和索引"""

    # 创建数据库引擎
    engine = create_async_engine(settings.database_url, echo=True)

    try:
        async with engine.begin() as conn:
            print("正在创建 pgvector 扩展...")

            # 创建必要的扩展
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
            await conn.execute(text('CREATE EXTENSION IF NOT EXISTS "uuid-ossp";'))

            print("正在创建数据库表...")

            # 创建所有表
            await conn.run_sync(Base.metadata.create_all)

            print("正在创建向量索引...")

            # 创建向量索引以优化相似度搜索性能
            # 使用 ivfflat 索引类型，适合大规模向量搜索
            vector_indexes = [
                "CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON document_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);",
                "CREATE INDEX IF NOT EXISTS idx_images_embedding ON document_images USING ivfflat (ocr_embedding vector_cosine_ops) WITH (lists = 100);",
                "CREATE INDEX IF NOT EXISTS idx_tables_embedding ON document_tables USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);",
                "CREATE INDEX IF NOT EXISTS idx_formulas_embedding ON document_formulas USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);",
            ]

            for index_sql in vector_indexes:
                try:
                    await conn.execute(text(index_sql))
                    print(f"成功创建索引: {index_sql.split()[5]}")
                except Exception as e:
                    print(f"创建索引时出现警告: {e}")
                    # 继续执行，因为索引可能已经存在

            print("数据库初始化完成！")

    except Exception as e:
        print(f"数据库初始化失败: {e}")
        raise
    finally:
        await engine.dispose()


async def verify_database_setup():
    """验证数据库设置是否正确"""

    engine = create_async_engine(settings.database_url, echo=False)

    try:
        async with engine.begin() as conn:
            print("正在验证数据库设置...")

            # 验证扩展安装
            result = await conn.execute(
                text("SELECT * FROM pg_extension WHERE extname = 'vector';")
            )
            extensions = result.fetchall()
            if extensions:
                print("✓ pgvector 扩展已安装")
            else:
                print("✗ pgvector 扩展未安装")

            # 验证表创建
            result = await conn.execute(
                text(
                    """
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = 'public'
                ORDER BY table_name;
            """
                )
            )
            tables = result.fetchall()
            expected_tables = [
                "account",
                "chat_sessions",
                "chat_messages",
                "session_modes",
                "file_uploads",
                "message_files",
                "documents",
                "document_chunks",
                "document_formulas",
                "document_images",
                "document_tables",
            ]

            found_tables = [table[0] for table in tables]
            print(f"找到的所有表: {found_tables}")

            for expected_table in expected_tables:
                if expected_table in found_tables:
                    print(f"✓ 表 {expected_table} 已创建")
                else:
                    print(f"✗ 表 {expected_table} 未找到")

            # 验证向量索引创建
            result = await conn.execute(
                text(
                    """
                SELECT indexname FROM pg_indexes
                WHERE tablename LIKE 'document%'
                AND indexname LIKE '%embedding%'
                ORDER BY indexname;
            """
                )
            )
            indexes = result.fetchall()
            found_indexes = [index[0] for index in indexes]
            print(f"找到的向量索引: {found_indexes}")

            print("数据库验证完成！")

    except Exception as e:
        print(f"数据库验证失败: {e}")
        raise
    finally:
        await engine.dispose()


if __name__ == "__main__":
    print("开始初始化文档 RAG 系统数据库...")
    asyncio.run(init_database())
    print("\n开始验证数据库设置...")
    asyncio.run(verify_database_setup())
