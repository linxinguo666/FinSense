#!/usr/bin/env python3
"""
数据库管理脚本
用于初始化、验证和管理文档 RAG 系统的数据库
"""
import asyncio
import os
import sys

# 添加项目根目录到 Python 路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.db.init_db import init_database, verify_database_setup


async def main():
    """主函数"""
    if len(sys.argv) < 2:
        # 未提供命令时，默认直接创建所有表（含必要扩展）
        print("未提供命令，默认执行：创建所有数据库表（含扩展）...")
        try:
            await create_all_tables()
            print("✓ 所有表创建完成！")
        except Exception as e:
            print(f"✗ 创建表失败: {e}")
            sys.exit(1)
        return

    command = sys.argv[1].lower()

    if command == "init":
        print("开始初始化文档 RAG 系统数据库...")
        try:
            await init_database()
            print("✓ 数据库初始化成功！")
        except Exception as e:
            print(f"✗ 数据库初始化失败: {e}")
            sys.exit(1)

    elif command in ("create", "create_all", "create-tables"):
        print("开始创建所有数据库表（含必要扩展）...")
        try:
            await create_all_tables()
            print("✓ 所有表创建完成！")
        except Exception as e:
            print(f"✗ 创建表失败: {e}")
            sys.exit(1)

    elif command == "verify":
        print("开始验证数据库设置...")
        try:
            await verify_database_setup()
            print("✓ 数据库验证成功！")
        except Exception as e:
            print(f"✗ 数据库验证失败: {e}")
            sys.exit(1)

    elif command == "migrate":
        print("开始执行数据库迁移...")
        try:
            await migrate_database()
            print("✓ 数据库迁移成功！")
        except Exception as e:
            print(f"✗ 数据库迁移失败: {e}")
            sys.exit(1)

    elif command == "reset":
        print("⚠️  警告：这将删除所有文档相关的数据！")
        confirm = input("请输入 'YES' 确认重置数据库: ")
        if confirm == "YES":
            await reset_database()
            print("✓ 数据库重置完成！")
        else:
            print("操作已取消")

    else:
        print(f"未知命令: {command}")
        print("使用方法:")
        print("  python manage_db.py init           - 初始化数据库（扩展/表/索引）")
        print("  python manage_db.py create         - 仅创建所有表（含扩展）")
        print("  python manage_db.py verify         - 验证数据库设置")
        print("  python manage_db.py migrate        - 执行数据库迁移")
        print("  python manage_db.py reset          - 重置数据库（危险操作）")
        sys.exit(1)


async def migrate_database():
    """执行数据库迁移 - 添加新字段/新表（如图表表）"""
    from app.core.config import settings
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(settings.database_url, echo=True)

    try:
        async with engine.begin() as conn:
            print("正在检查数据库表结构...")
            
            # 检查 document_tables 表是否存在新字段
            check_columns_sql = """
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'document_tables' 
            AND column_name IN ('associated_title', 'title_distance');
            """
            
            result = await conn.execute(text(check_columns_sql))
            existing_columns = [row[0] for row in result]
            
            print(f"现有字段: {existing_columns}")
            
            # 添加 associated_title 字段
            if 'associated_title' not in existing_columns:
                print("添加 associated_title 字段...")
                add_title_sql = """
                ALTER TABLE document_tables 
                ADD COLUMN associated_title TEXT;
                """
                await conn.execute(text(add_title_sql))
                print("✓ associated_title 字段添加成功")
            else:
                print("✓ associated_title 字段已存在")
            
            # 添加 title_distance 字段
            if 'title_distance' not in existing_columns:
                print("添加 title_distance 字段...")
                add_distance_sql = """
                ALTER TABLE document_tables 
                ADD COLUMN title_distance FLOAT;
                """
                await conn.execute(text(add_distance_sql))
                print("✓ title_distance 字段添加成功")
            else:
                print("✓ title_distance 字段已存在")
            
            # 检查是否所有字段都已存在
            if len(existing_columns) == 2:
                print("所有迁移字段已存在，无需修改")
            else:
                print("数据库迁移完成！新字段已添加到 document_tables 表")

            # 创建 document_charts 表（如果不存在）
            print("检查 document_charts 表是否存在...")
            check_table_sql = """
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = 'document_charts'
            );
            """
            result = await conn.execute(text(check_table_sql))
            exists = result.scalar()

            if not exists:
                print("创建 document_charts 表...")
                create_table_sql = """
                CREATE TABLE IF NOT EXISTS document_charts (
                    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
                    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    session_id VARCHAR(255) NOT NULL,
                    page_number INTEGER,
                    position_x FLOAT,
                    position_y FLOAT,
                    image_path TEXT,
                    chart_type VARCHAR(50),
                    title TEXT,
                    associated_title TEXT,
                    title_distance FLOAT,
                    x_axis_label TEXT,
                    y_axis_label TEXT,
                    series JSONB,
                    data_points JSONB,
                    summary TEXT,
                    embedding vector(768),
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                """
                await conn.execute(text(create_table_sql))
                print("✓ document_charts 表创建成功")
            else:
                print("✓ document_charts 表已存在")

            # 若表已存在，则检查并补齐缺失的列
            check_chart_cols_sql = """
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'document_charts';
            """
            result = await conn.execute(text(check_chart_cols_sql))
            existing_chart_cols = {row[0] for row in result}

            if 'associated_title' not in existing_chart_cols:
                print("为 document_charts 添加 associated_title 列...")
                try:
                    await conn.execute(
                        text("ALTER TABLE document_charts ADD COLUMN associated_title TEXT;")
                    )
                    print("✓ associated_title 列添加成功")
                except Exception as e:
                    print(f"添加 associated_title 列失败: {e}")

            if 'title_distance' not in existing_chart_cols:
                print("为 document_charts 添加 title_distance 列...")
                try:
                    await conn.execute(
                        text("ALTER TABLE document_charts ADD COLUMN title_distance FLOAT;")
                    )
                    print("✓ title_distance 列添加成功")
                except Exception as e:
                    print(f"添加 title_distance 列失败: {e}")
                
    except Exception as e:
        print(f"迁移过程中出现错误: {e}")
        raise
    finally:
        await engine.dispose()


async def create_all_tables():
    """创建数据库所有表（并确保必要扩展存在）。"""
    from app.core.config import settings
    from app.db.base import Base

    # 导入模型，确保所有模型已注册到 Base.metadata
    from app.models.account import Account  # noqa: F401
    from app.models.chat import ChatMessage, ChatSession, SessionMode  # noqa: F401
    from app.models.document import (  # noqa: F401
        Document,
        DocumentChunk,
        DocumentFormula,
        DocumentImage,
        DocumentTable,
        DocumentChart,
    )
    from app.models.file_upload import FileUpload, MessageFile  # noqa: F401
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(settings.database_url, echo=True)

    try:
        async with engine.begin() as conn:
            print("正在创建必要扩展（如不存在）：vector、uuid-ossp ...")
            # 确保必要扩展存在
            await conn.execute(text('CREATE EXTENSION IF NOT EXISTS "uuid-ossp";'))
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))

            print("正在创建所有数据库表...")
            await conn.run_sync(Base.metadata.create_all)

    except Exception as e:
        print(f"创建数据库表失败: {e}")
        raise
    finally:
        await engine.dispose()


async def reset_database():
    """重置数据库（删除所有表并重新创建）"""
    from app.core.config import settings
    from app.db.base import Base

    # Import all models to ensure they are registered
    from app.models.account import Account  # noqa
    from app.models.chat import ChatMessage, ChatSession, SessionMode  # noqa
    from app.models.document import DocumentChunk  # noqa
    from app.models.document import (
        Document,
        DocumentFormula,
        DocumentImage,
        DocumentTable,
    )
    from app.models.file_upload import FileUpload, MessageFile  # noqa
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(settings.database_url, echo=True)

    try:
        async with engine.begin() as conn:
            print("正在删除现有表...")

            # 删除所有表（按依赖关系顺序）
            tables_to_drop = [
                "message_files",
                "file_uploads",
                "session_modes",
                "chat_messages",
                "chat_sessions",
                "document_formulas",
                "document_tables",
                "document_images",
                "document_chunks",
                "documents",
                "account",
            ]

            for table in tables_to_drop:
                try:
                    await conn.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE;"))
                    print(f"已删除表: {table}")
                except Exception as e:
                    print(f"删除表 {table} 时出现警告: {e}")

            print("正在重新创建表...")
            await conn.run_sync(Base.metadata.create_all)

            print("正在重新创建索引...")
            vector_indexes = [
                "CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON document_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);",
                "CREATE INDEX IF NOT EXISTS idx_images_embedding ON document_images USING ivfflat (ocr_embedding vector_cosine_ops) WITH (lists = 100);",
                "CREATE INDEX IF NOT EXISTS idx_tables_embedding ON document_tables USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);",
                "CREATE INDEX IF NOT EXISTS idx_formulas_embedding ON document_formulas USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);",
                "CREATE INDEX IF NOT EXISTS idx_charts_embedding ON document_charts USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);",
            ]

            for index_sql in vector_indexes:
                try:
                    await conn.execute(text(index_sql))
                except Exception as e:
                    print(f"创建索引时出现警告: {e}")

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
