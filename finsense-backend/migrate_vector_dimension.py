#!/usr/bin/env python3
"""
向量维度迁移脚本
将所有向量列从 1536 维（OpenAI）迁移到 768 维（BGE 本地模型）
"""
import asyncio
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.core.config import settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


async def migrate_vector_dimensions():
    """
    修改所有向量列的维度从 1536 改为 768
    
    步骤：
    1. 删除所有现有的向量数据（因为维度不兼容）
    2. 修改列类型为 vector(768)
    3. 重建向量索引
    """
    engine = create_async_engine(settings.database_url, echo=True)
    
    try:
        async with engine.begin() as conn:
            print("=" * 80)
            print("开始向量维度迁移：1536 维 → 768 维")
            print("=" * 80)
            
            # 定义需要修改的表和列
            vector_columns = [
                ("document_chunks", "embedding"),
                ("document_images", "ocr_embedding"),
                ("document_tables", "embedding"),
                ("document_formulas", "embedding"),
                ("document_charts", "embedding"),
            ]
            
            for table_name, column_name in vector_columns:
                print(f"\n处理表: {table_name}.{column_name}")
                
                # 1. 检查表是否存在
                check_table = f"""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_name = '{table_name}'
                );
                """
                result = await conn.execute(text(check_table))
                exists = result.scalar()
                
                if not exists:
                    print(f"  ⚠️  表 {table_name} 不存在，跳过")
                    continue
                
                # 2. 删除该列的旧索引
                index_name = f"idx_{table_name.replace('document_', '')}_embedding"
                drop_index_sql = f"DROP INDEX IF EXISTS {index_name};"
                print(f"  - 删除旧索引: {index_name}")
                await conn.execute(text(drop_index_sql))
                
                # 3. 删除该列（连同旧数据）
                drop_column_sql = f"ALTER TABLE {table_name} DROP COLUMN IF EXISTS {column_name};"
                print(f"  - 删除旧列: {column_name} (包含旧的 1536 维数据)")
                await conn.execute(text(drop_column_sql))
                
                # 4. 重新创建列（新维度）
                add_column_sql = f"ALTER TABLE {table_name} ADD COLUMN {column_name} vector(768);"
                print(f"  - 创建新列: {column_name} (768 维)")
                await conn.execute(text(add_column_sql))
                
                # 5. 重建索引（使用新维度）
                create_index_sql = f"""
                CREATE INDEX {index_name} 
                ON {table_name} 
                USING ivfflat ({column_name} vector_cosine_ops) 
                WITH (lists = 100);
                """
                print(f"  - 重建索引: {index_name}")
                await conn.execute(text(create_index_sql))
                
                print(f"  ✓ {table_name}.{column_name} 迁移完成")
            
            print("\n" + "=" * 80)
            print("✓ 向量维度迁移成功完成！")
            print("=" * 80)
            print("\n重要提示：")
            print("1. 所有旧的向量数据已被删除（因为维度不兼容）")
            print("2. 请重新上传文档以生成新的 768 维向量")
            print("3. 新系统使用本地 BGE 模型，完全免费且支持中英文")
            print("=" * 80)
    
    except Exception as e:
        print(f"\n✗ 迁移失败: {e}")
        raise
    finally:
        await engine.dispose()


if __name__ == "__main__":
    print("\n⚠️  警告：此操作将删除所有现有的向量数据！")
    print("原因：OpenAI (1536维) 和 BGE (768维) 的向量维度不兼容\n")
    
    confirm = input("确认执行迁移？输入 'YES' 继续: ")
    if confirm == "YES":
        asyncio.run(migrate_vector_dimensions())
    else:
        print("操作已取消")

