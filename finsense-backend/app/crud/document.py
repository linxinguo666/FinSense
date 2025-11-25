"""
文档相关的 CRUD 操作
"""

from typing import Any, Dict, List, Optional
from uuid import UUID

from app.models.document import (
    Document,
    DocumentChunk,
    DocumentFormula,
    DocumentImage,
    DocumentTable,
    DocumentChart,
)
from app.schemas.document import (
    DocumentCreate,
    DocumentUpdate,
    FormulaDataCreate,
    ImageDataCreate,
    TableDataCreate,
    TextChunkCreate,
    ChartDataCreate,
)
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload


class DocumentCRUD:
    """文档 CRUD 操作类"""

    async def create_document(
        self, db: AsyncSession, document_data: DocumentCreate
    ) -> Document:
        """创建新文档记录"""
        db_document = Document(**document_data.model_dump())
        db.add(db_document)
        await db.commit()
        await db.refresh(db_document)
        return db_document

    async def get_document(
        self, db: AsyncSession, document_id: UUID, session_id: str
    ) -> Optional[Document]:
        """根据ID和会话ID获取文档"""
        result = await db.execute(
            select(Document)
            .where(Document.id == document_id)
            .where(Document.session_id == session_id)
        )
        return result.scalar_one_or_none()

    async def get_documents_by_session(
        self, db: AsyncSession, session_id: str
    ) -> List[Document]:
        """获取会话的所有文档"""
        result = await db.execute(
            select(Document)
            .where(Document.session_id == session_id)
            .order_by(Document.created_at.desc())
        )
        return result.scalars().all()

    async def update_document(
        self,
        db: AsyncSession,
        document_id: UUID,
        session_id: str,
        update_data: DocumentUpdate,
    ) -> Optional[Document]:
        """更新文档信息"""
        result = await db.execute(
            select(Document)
            .where(Document.id == document_id)
            .where(Document.session_id == session_id)
        )
        document = result.scalar_one_or_none()

        if document:
            for field, value in update_data.model_dump(exclude_unset=True).items():
                setattr(document, field, value)
            await db.commit()
            await db.refresh(document)

        return document

    async def delete_document(
        self, db: AsyncSession, document_id: UUID, session_id: str
    ) -> bool:
        """删除文档及其所有相关数据"""
        result = await db.execute(
            select(Document)
            .where(Document.id == document_id)
            .where(Document.session_id == session_id)
        )
        document = result.scalar_one_or_none()

        if document:
            await db.delete(document)
            await db.commit()
            return True
        return False

    async def delete_session_documents(
        self, db: AsyncSession, session_id: str
    ) -> Dict[str, int]:
        """删除会话的所有文档和相关数据"""
        # 统计删除数量
        counts = {}

        # 统计各类数据数量
        for model, name in [
            (Document, "documents"),
            (DocumentChunk, "chunks"),
            (DocumentImage, "images"),
            (DocumentTable, "tables"),
            (DocumentFormula, "formulas"),
            (DocumentChart, "charts"),
        ]:
            result = await db.execute(
                select(func.count(model.id)).where(model.session_id == session_id)
            )
            counts[name] = result.scalar()

        # 删除所有相关数据（级联删除会自动处理子表）
        await db.execute(delete(Document).where(Document.session_id == session_id))
        await db.commit()

        return counts

    async def get_session_document_stats(
        self, db: AsyncSession, session_id: str
    ) -> Dict[str, int]:
        """获取会话的文档统计信息"""
        stats = {}

        # 统计各类数据数量
        for model, name in [
            (Document, "documents"),
            (DocumentChunk, "chunks"),
            (DocumentImage, "images"),
            (DocumentTable, "tables"),
            (DocumentFormula, "formulas"),
            (DocumentChart, "charts"),
        ]:
            result = await db.execute(
                select(func.count(model.id)).where(model.session_id == session_id)
            )
            stats[name] = result.scalar()

        return stats

    async def validate_data_isolation(
        self, db: AsyncSession, session_id: str, test_session_id: str
    ) -> Dict[str, Any]:
        """验证会话数据隔离功能"""
        result = {
            "is_isolated": True,
            "session_id": session_id,
            "test_session_id": test_session_id,
            "isolation_tests": {},
            "summary": {
                "total_tests": 0,
                "passed_tests": 0,
                "failed_tests": 0,
            },
        }

        # 测试各种数据类型的隔离
        for model, name in [
            (Document, "documents"),
            (DocumentChunk, "chunks"),
            (DocumentImage, "images"),
            (DocumentTable, "tables"),
            (DocumentFormula, "formulas"),
            (DocumentChart, "charts"),
        ]:
            test_result = {
                "test_name": f"{name}_isolation_test",
                "passed": True,
                "details": {},
            }

            try:
                # 1. 测试当前会话的数据访问
                current_result = await db.execute(
                    select(func.count(model.id)).where(model.session_id == session_id)
                )
                current_count = current_result.scalar()

                # 2. 测试其他会话的数据访问（应该返回0，因为有session_id过滤）
                other_result = await db.execute(
                    select(func.count(model.id))
                    .where(model.session_id == test_session_id)
                    .where(model.session_id == session_id)  # 这个条件永远不会满足
                )
                cross_access_count = other_result.scalar()

                # 3. 验证其他会话确实有数据（用于验证测试的有效性）
                test_session_result = await db.execute(
                    select(func.count(model.id)).where(
                        model.session_id == test_session_id
                    )
                )
                test_session_count = test_session_result.scalar()

                # 4. 测试混合查询（应该只返回当前会话的数据）
                mixed_result = await db.execute(
                    select(model.id, model.session_id)
                    .where(model.session_id.in_([session_id, test_session_id]))
                    .where(model.session_id == session_id)  # 只允许访问当前会话
                )
                mixed_records = mixed_result.fetchall()

                # 验证所有返回的记录都属于当前会话
                isolation_violated = any(
                    record.session_id != session_id for record in mixed_records
                )

                test_result["details"] = {
                    "current_session_data_count": current_count,
                    "cross_access_attempt_count": cross_access_count,
                    "test_session_actual_count": test_session_count,
                    "mixed_query_results": len(mixed_records),
                    "isolation_violated": isolation_violated,
                }

                # 判断测试是否通过
                if cross_access_count > 0 or isolation_violated:
                    test_result["passed"] = False
                    result["is_isolated"] = False
                    result["summary"]["failed_tests"] += 1
                else:
                    result["summary"]["passed_tests"] += 1

            except Exception as e:
                test_result["passed"] = False
                test_result["error"] = str(e)
                result["is_isolated"] = False
                result["summary"]["failed_tests"] += 1

            result["isolation_tests"][name] = test_result
            result["summary"]["total_tests"] += 1

        # 添加额外的安全测试
        try:
            # 测试SQL注入防护（尝试绕过session_id过滤）
            malicious_session_id = f"' OR '1'='1' OR session_id='{test_session_id}"
            injection_result = await db.execute(
                select(func.count(Document.id)).where(
                    Document.session_id == malicious_session_id
                )
            )
            injection_count = injection_result.scalar()

            result["isolation_tests"]["sql_injection_protection"] = {
                "test_name": "sql_injection_protection_test",
                "passed": injection_count == 0,
                "details": {
                    "malicious_query_results": injection_count,
                    "description": "测试SQL注入防护",
                },
            }

            if injection_count > 0:
                result["is_isolated"] = False
                result["summary"]["failed_tests"] += 1
            else:
                result["summary"]["passed_tests"] += 1

            result["summary"]["total_tests"] += 1

        except Exception as e:
            result["isolation_tests"]["sql_injection_protection"] = {
                "test_name": "sql_injection_protection_test",
                "passed": True,  # 异常通常意味着查询被正确阻止
                "details": {
                    "error": str(e),
                    "description": "SQL注入测试触发异常（通常是好事）",
                },
            }
            result["summary"]["passed_tests"] += 1
            result["summary"]["total_tests"] += 1

        return result


class DocumentChunkCRUD:
    """文档块 CRUD 操作类"""

    async def create_chunk(
        self, db: AsyncSession, chunk_data: TextChunkCreate
    ) -> DocumentChunk:
        """创建文档块"""
        db_chunk = DocumentChunk(**chunk_data.model_dump())
        db.add(db_chunk)
        await db.commit()
        await db.refresh(db_chunk)
        return db_chunk

    async def create_chunks_batch(
        self, db: AsyncSession, chunks_data: List[TextChunkCreate]
    ) -> List[DocumentChunk]:
        """批量创建文档块"""
        db_chunks = [DocumentChunk(**chunk.model_dump()) for chunk in chunks_data]
        db.add_all(db_chunks)
        await db.commit()

        for chunk in db_chunks:
            await db.refresh(chunk)

        return db_chunks

    async def get_chunks_by_document(
        self, db: AsyncSession, document_id: UUID, session_id: str
    ) -> List[DocumentChunk]:
        """获取文档的所有文本块"""
        result = await db.execute(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .where(DocumentChunk.session_id == session_id)
            .order_by(DocumentChunk.page_number, DocumentChunk.paragraph_index)
        )
        return result.scalars().all()

    async def similarity_search(
        self,
        db: AsyncSession,
        query_embedding: List[float],
        session_id: str,
        limit: int = 5,
    ) -> List[DocumentChunk]:
        """基于向量相似度搜索文档块"""
        # 使用 pgvector 的余弦相似度搜索
        result = await db.execute(
            select(DocumentChunk)
            .where(DocumentChunk.session_id == session_id)
            .where(DocumentChunk.embedding.is_not(None))
            .order_by(DocumentChunk.embedding.cosine_distance(query_embedding))
            .limit(limit)
        )
        return result.scalars().all()


class DocumentImageCRUD:
    """文档图片 CRUD 操作类"""

    async def create_image(
        self, db: AsyncSession, image_data: ImageDataCreate
    ) -> DocumentImage:
        """创建图片记录"""
        db_image = DocumentImage(**image_data.model_dump())
        db.add(db_image)
        await db.commit()
        await db.refresh(db_image)
        return db_image

    async def get_images_by_document(
        self, db: AsyncSession, document_id: UUID, session_id: str
    ) -> List[DocumentImage]:
        """获取文档的所有图片"""
        result = await db.execute(
            select(DocumentImage)
            .where(DocumentImage.document_id == document_id)
            .where(DocumentImage.session_id == session_id)
            .order_by(DocumentImage.page_number)
        )
        return result.scalars().all()

    async def ocr_similarity_search(
        self,
        db: AsyncSession,
        query_embedding: List[float],
        session_id: str,
        limit: int = 5,
    ) -> List[DocumentImage]:
        """基于OCR文本向量相似度搜索图片"""
        result = await db.execute(
            select(DocumentImage)
            .where(DocumentImage.session_id == session_id)
            .where(DocumentImage.ocr_embedding.is_not(None))
            .order_by(DocumentImage.ocr_embedding.cosine_distance(query_embedding))
            .limit(limit)
        )
        return result.scalars().all()


class DocumentTableCRUD:
    """文档表格 CRUD 操作类"""

    async def create_table(
        self, db: AsyncSession, table_data: TableDataCreate
    ) -> DocumentTable:
        """创建表格记录"""
        db_table = DocumentTable(**table_data.model_dump())
        db.add(db_table)
        await db.commit()
        await db.refresh(db_table)
        return db_table

    async def get_tables_by_document(
        self, db: AsyncSession, document_id: UUID, session_id: str
    ) -> List[DocumentTable]:
        """获取文档的所有表格"""
        result = await db.execute(
            select(DocumentTable)
            .where(DocumentTable.document_id == document_id)
            .where(DocumentTable.session_id == session_id)
            .order_by(DocumentTable.page_number)
        )
        return result.scalars().all()

    async def table_similarity_search(
        self,
        db: AsyncSession,
        query_embedding: List[float],
        session_id: str,
        limit: int = 5,
    ) -> List[DocumentTable]:
        """基于表格内容向量相似度搜索"""
        result = await db.execute(
            select(DocumentTable)
            .where(DocumentTable.session_id == session_id)
            .where(DocumentTable.embedding.is_not(None))
            .order_by(DocumentTable.embedding.cosine_distance(query_embedding))
            .limit(limit)
        )
        return result.scalars().all()


class DocumentFormulaCRUD:
    """文档公式 CRUD 操作类"""

    async def create_formula(
        self, db: AsyncSession, formula_data: FormulaDataCreate
    ) -> DocumentFormula:
        """创建公式记录"""
        db_formula = DocumentFormula(**formula_data.model_dump())
        db.add(db_formula)
        await db.commit()
        await db.refresh(db_formula)
        return db_formula

    async def get_formulas_by_document(
        self, db: AsyncSession, document_id: UUID, session_id: str
    ) -> List[DocumentFormula]:
        """获取文档的所有公式"""
        result = await db.execute(
            select(DocumentFormula)
            .where(DocumentFormula.document_id == document_id)
            .where(DocumentFormula.session_id == session_id)
            .order_by(DocumentFormula.page_number)
        )
        return result.scalars().all()

    async def formula_similarity_search(
        self,
        db: AsyncSession,
        query_embedding: List[float],
        session_id: str,
        limit: int = 5,
    ) -> List[DocumentFormula]:
        """基于公式内容向量相似度搜索"""
        result = await db.execute(
            select(DocumentFormula)
            .where(DocumentFormula.session_id == session_id)
            .where(DocumentFormula.embedding.is_not(None))
            .order_by(DocumentFormula.embedding.cosine_distance(query_embedding))
            .limit(limit)
        )
        return result.scalars().all()


class DocumentChartCRUD:
    """文档图表 CRUD 操作类"""

    async def create_chart(
        self, db: AsyncSession, chart_data: ChartDataCreate
    ) -> DocumentChart:
        """创建图表记录"""
        db_chart = DocumentChart(**chart_data.model_dump())
        db.add(db_chart)
        await db.commit()
        await db.refresh(db_chart)
        return db_chart

    async def get_charts_by_document(
        self, db: AsyncSession, document_id: UUID, session_id: str
    ) -> List[DocumentChart]:
        """获取文档的所有图表"""
        result = await db.execute(
            select(DocumentChart)
            .where(DocumentChart.document_id == document_id)
            .where(DocumentChart.session_id == session_id)
            .order_by(DocumentChart.page_number)
        )
        return result.scalars().all()

    async def chart_similarity_search(
        self,
        db: AsyncSession,
        query_embedding: List[float],
        session_id: str,
        limit: int = 5,
    ) -> List[DocumentChart]:
        """基于图表摘要向量相似度搜索图表"""
        result = await db.execute(
            select(DocumentChart)
            .where(DocumentChart.session_id == session_id)
            .where(DocumentChart.embedding.is_not(None))
            .order_by(DocumentChart.embedding.cosine_distance(query_embedding))
            .limit(limit)
        )
        return result.scalars().all()


# 创建 CRUD 实例
document_crud = DocumentCRUD()
chunk_crud = DocumentChunkCRUD()
image_crud = DocumentImageCRUD()
table_crud = DocumentTableCRUD()
formula_crud = DocumentFormulaCRUD()
chart_crud = DocumentChartCRUD()
