"""
向量存储和检索服务
实现多模态内容的向量存储、检索和相关性排序功能
"""

import logging
from typing import Any, Dict, List, Optional, Tuple, Union
from uuid import UUID

from app.crud.document import chunk_crud, formula_crud, image_crud, table_crud, chart_crud
from app.models.document import (
    DocumentChunk,
    DocumentFormula,
    DocumentImage,
    DocumentTable,
    DocumentChart,
)
from app.schemas.document import SourceReference
from app.services.vector_service import VectorService, VectorServiceError
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class VectorStorageService:
    """向量存储和检索服务类"""

    def __init__(self, vector_service: VectorService):
        """
        初始化向量存储服务

        Args:
            vector_service: 向量生成服务实例
        """
        self.vector_service = vector_service

    async def store_text_chunks_with_embeddings(
        self,
        db: AsyncSession,
        document_id: UUID,
        session_id: str,
        text_chunks: List[Dict[str, Any]],
    ) -> List[DocumentChunk]:
        """
        存储文本块并生成向量嵌入

        Args:
            db: 数据库会话
            document_id: 文档ID
            session_id: 会话ID
            text_chunks: 文本块数据列表

        Returns:
            创建的文档块列表

        Raises:
            VectorServiceError: 向量生成失败时抛出
        """
        try:
            # 提取文本内容用于生成向量
            texts = [chunk["content"] for chunk in text_chunks]

            # 批量生成向量嵌入
            embeddings = self.vector_service.generate_embeddings_batch(texts)

            # 准备数据库记录
            chunk_records = []
            for i, chunk_data in enumerate(text_chunks):
                chunk_record = {
                    "document_id": document_id,
                    "session_id": session_id,
                    "content": chunk_data["content"],
                    "page_number": chunk_data.get("page_number"),
                    "paragraph_index": chunk_data.get("paragraph_index"),
                    "position_x": chunk_data.get("position_x"),
                    "position_y": chunk_data.get("position_y"),
                    "embedding": embeddings[i],
                }
                chunk_records.append(chunk_record)

            # 批量存储到数据库
            from app.schemas.document import TextChunkCreate

            chunk_creates = [TextChunkCreate(**record) for record in chunk_records]
            db_chunks = await chunk_crud.create_chunks_batch(db, chunk_creates)

            logger.info(f"Stored {len(db_chunks)} text chunks with embeddings")
            return db_chunks

        except Exception as e:
            logger.error(f"Failed to store text chunks with embeddings: {e}")
            raise VectorServiceError(f"Failed to store text chunks: {e}")

    async def store_image_with_ocr_embedding(
        self,
        db: AsyncSession,
        document_id: UUID,
        session_id: str,
        image_data: Dict[str, Any],
    ) -> DocumentImage:
        """
        存储图片数据并为OCR文本生成向量嵌入

        Args:
            db: 数据库会话
            document_id: 文档ID
            session_id: 会话ID
            image_data: 图片数据

        Returns:
            创建的图片记录
        """
        try:
            ocr_embedding = None
            if image_data.get("ocr_text"):
                # 为OCR文本生成向量嵌入
                ocr_embedding = self.vector_service.generate_embedding(
                    image_data["ocr_text"]
                )

            # 准备数据库记录
            from app.schemas.document import ImageDataCreate

            image_create = ImageDataCreate(
                document_id=document_id,
                session_id=session_id,
                image_path=image_data["image_path"],
                page_number=image_data.get("page_number"),
                position_x=image_data.get("position_x"),
                position_y=image_data.get("position_y"),
                width=image_data.get("width"),
                height=image_data.get("height"),
                ocr_text=image_data.get("ocr_text"),
                ocr_embedding=ocr_embedding,
            )

            db_image = await image_crud.create_image(db, image_create)
            logger.info(f"Stored image with OCR embedding: {image_data['image_path']}")
            return db_image

        except Exception as e:
            logger.error(f"Failed to store image with OCR embedding: {e}")
            raise VectorServiceError(f"Failed to store image: {e}")

    async def store_table_with_embedding(
        self,
        db: AsyncSession,
        document_id: UUID,
        session_id: str,
        table_data: Dict[str, Any],
    ) -> DocumentTable:
        """
        存储表格数据并生成向量嵌入

        Args:
            db: 数据库会话
            document_id: 文档ID
            session_id: 会话ID
            table_data: 表格数据

        Returns:
            创建的表格记录
        """
        try:
            embedding = None
            if table_data.get("table_text"):
                # 为表格文本生成向量嵌入
                embedding = self.vector_service.generate_embedding(
                    table_data["table_text"]
                )

            # 准备数据库记录
            from app.schemas.document import TableDataCreate

            table_create = TableDataCreate(
                document_id=document_id,
                session_id=session_id,
                page_number=table_data.get("page_number"),
                position_x=table_data.get("position_x"),
                position_y=table_data.get("position_y"),
                table_data=table_data["table_data"],
                table_text=table_data.get("table_text"),
                embedding=embedding,
            )

            db_table = await table_crud.create_table(db, table_create)
            logger.info(
                f"Stored table with embedding on page {table_data.get('page_number')}"
            )
            return db_table

        except Exception as e:
            logger.error(f"Failed to store table with embedding: {e}")
            raise VectorServiceError(f"Failed to store table: {e}")

    async def store_formula_with_embedding(
        self,
        db: AsyncSession,
        document_id: UUID,
        session_id: str,
        formula_data: Dict[str, Any],
    ) -> DocumentFormula:
        """
        存储公式数据并生成向量嵌入

        Args:
            db: 数据库会话
            document_id: 文档ID
            session_id: 会话ID
            formula_data: 公式数据

        Returns:
            创建的公式记录
        """
        try:
            # 为公式文本描述生成向量嵌入
            embedding_text = (
                formula_data.get("text_description") or formula_data["latex_content"]
            )
            embedding = self.vector_service.generate_embedding(embedding_text)

            # 准备数据库记录
            from app.schemas.document import FormulaDataCreate

            formula_create = FormulaDataCreate(
                document_id=document_id,
                session_id=session_id,
                page_number=formula_data.get("page_number"),
                position_x=formula_data.get("position_x"),
                position_y=formula_data.get("position_y"),
                latex_content=formula_data["latex_content"],
                text_description=formula_data.get("text_description"),
                embedding=embedding,
            )

            db_formula = await formula_crud.create_formula(db, formula_create)
            logger.info(
                f"Stored formula with embedding on page {formula_data.get('page_number')}"
            )
            return db_formula

        except Exception as e:
            logger.error(f"Failed to store formula with embedding: {e}")
            raise VectorServiceError(f"Failed to store formula: {e}")

    async def multi_modal_similarity_search(
        self,
        db: AsyncSession,
        query: str,
        session_id: str,
        top_k: int = 10,
        content_types: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        多模态内容相似度搜索

        Args:
            db: 数据库会话
            query: 查询文本
            session_id: 会话ID
            top_k: 返回结果数量
            content_types: 内容类型过滤 ['text', 'image', 'table', 'formula']

        Returns:
            搜索结果列表，包含内容和相似度分数
        """
        try:
            logger.info(
                f"Multi-modal similarity search for session {session_id}, query: '{query[:50]}...', top_k: {top_k}"
            )

            # 生成查询向量
            query_embedding = self.vector_service.generate_embedding(query)

            # 默认搜索所有类型
            if content_types is None:
                content_types = ["text", "image", "table", "formula", "chart"]

            all_results = []
            logger.info(f"Searching content types: {content_types}")

            # 搜索文本块
            if "text" in content_types:
                logger.info(f"Searching text chunks for session {session_id}")
                text_results = await chunk_crud.similarity_search(
                    db, query_embedding, session_id, limit=top_k
                )
                logger.info(f"Found {len(text_results)} text chunks")
                for chunk in text_results:
                    similarity = self._calculate_similarity_score(
                        query_embedding, chunk.embedding
                    )
                    all_results.append(
                        {
                            "content_type": "text",
                            "content": chunk.content,
                            "similarity": similarity,
                            "page_number": chunk.page_number,
                            "position": {"x": chunk.position_x, "y": chunk.position_y},
                            "document_id": chunk.document_id,
                            "id": chunk.id,
                        }
                    )

            # 搜索图片OCR文本
            if "image" in content_types:
                image_results = await image_crud.ocr_similarity_search(
                    db, query_embedding, session_id, limit=top_k
                )
                for image in image_results:
                    if image.ocr_embedding is not None:
                        similarity = self._calculate_similarity_score(
                            query_embedding, image.ocr_embedding
                        )
                        all_results.append(
                            {
                                "content_type": "image",
                                "content": image.ocr_text or "",
                                "similarity": similarity,
                                "page_number": image.page_number,
                                "position": {
                                    "x": image.position_x,
                                    "y": image.position_y,
                                },
                                "document_id": image.document_id,
                                "id": image.id,
                                "image_path": image.image_path,
                                "document_name": None,
                            }
                        )

            # 搜索表格
            if "table" in content_types:
                table_results = await table_crud.table_similarity_search(
                    db, query_embedding, session_id, limit=top_k
                )
                for table in table_results:
                    if table.embedding is not None:
                        similarity = self._calculate_similarity_score(
                            query_embedding, table.embedding
                        )
                        all_results.append(
                            {
                                "content_type": "table",
                                "content": table.table_text or "",
                                "similarity": similarity,
                                "page_number": table.page_number,
                                "position": {
                                    "x": table.position_x,
                                    "y": table.position_y,
                                },
                                "document_id": table.document_id,
                                "id": table.id,
                                "table_data": table.table_data,
                            }
                        )

            # 搜索公式
            if "formula" in content_types:
                formula_results = await formula_crud.formula_similarity_search(
                    db, query_embedding, session_id, limit=top_k
                )
                for formula in formula_results:
                    if formula.embedding is not None:
                        similarity = self._calculate_similarity_score(
                            query_embedding, formula.embedding
                        )
                        all_results.append(
                            {
                                "content_type": "formula",
                                "content": formula.text_description
                                or formula.latex_content,
                                "similarity": similarity,
                                "page_number": formula.page_number,
                                "position": {
                                    "x": formula.position_x,
                                    "y": formula.position_y,
                                },
                                "document_id": formula.document_id,
                                "id": formula.id,
                                "latex_content": formula.latex_content,
                            }
                        )

            # 搜索图表（使用summary嵌入）
            if "chart" in content_types:
                logger.info(f"Searching chart data for session {session_id}")
                chart_results = await chart_crud.chart_similarity_search(
                    db, query_embedding, session_id, limit=top_k
                )
                logger.info(f"Found {len(chart_results)} charts")
                
                for idx, chart in enumerate(chart_results):
                    if chart.embedding is not None:
                        similarity = self._calculate_similarity_score(
                            query_embedding, chart.embedding
                        )
                        
                        chart_result = {
                            "content_type": "chart",
                            "content": chart.summary or chart.associated_title or chart.title or "",
                            "similarity": similarity,
                            "page_number": chart.page_number,
                            "position": {
                                "x": chart.position_x,
                                "y": chart.position_y,
                            },
                            "document_id": chart.document_id,
                            "id": chart.id,
                            "chart_type": chart.chart_type,
                            "title": chart.title,
                            "associated_title": chart.associated_title,
                            "image_path": chart.image_path,
                            "series": chart.series,
                            "data_points": chart.data_points,
                            "x_axis_label": chart.x_axis_label,
                            "y_axis_label": chart.y_axis_label,
                        }
                        
                        all_results.append(chart_result)
                        logger.info(
                            f"  图表{idx+1}: 类型={chart.chart_type}, "
                            f"页面={chart.page_number}, "
                            f"相似度={similarity:.4f}, "
                            f"关联标题='{chart.associated_title or '无'}', "
                            f"标题='{chart.title or '无'}', "
                            f"摘要='{(chart.summary or '')[:50]}...', "
                            f"图片路径={chart.image_path}"
                        )
                    else:
                        logger.warning(
                            f"图表{idx+1}(页面{chart.page_number})没有embedding，跳过"
                        )

            # 按相似度排序并返回top_k结果
            all_results.sort(key=lambda x: x["similarity"], reverse=True)
            top_results = all_results[:top_k]

            logger.info(f"Multi-modal search returned {len(top_results)} results")
            return top_results

        except Exception as e:
            logger.error(f"Multi-modal similarity search failed: {e}")
            raise VectorServiceError(f"Search failed: {e}")

    async def get_document_context(
        self,
        db: AsyncSession,
        query: str,
        session_id: str,
        max_context_length: int = 4000,
        top_k: int = 5,
    ) -> Tuple[str, List[SourceReference]]:
        """
        获取查询相关的文档上下文

        Args:
            db: 数据库会话
            query: 查询文本
            session_id: 会话ID
            max_context_length: 最大上下文长度
            top_k: 检索结果数量

        Returns:
            (上下文文本, 来源引用列表)
        """
        try:
            logger.info(
                f"Starting document context retrieval for query: '{query[:50]}...' in session {session_id}"
            )

            # 执行多模态搜索
            search_results = await self.multi_modal_similarity_search(
                db, query, session_id, top_k=top_k
            )

            logger.info(f"Similarity search returned {len(search_results)} results")
            if search_results:
                for i, result in enumerate(search_results[:3]):  # 只打印前3个结果
                    logger.info(
                        f"  Result {i+1}: type={result.get('content_type')}, similarity={result.get('similarity'):.4f}, content='{result.get('content', '')[:50]}...'"
                    )

            if not search_results:
                logger.warning(f"No search results found for session {session_id}")
                return "", []

            # 构建上下文和来源引用
            context_parts = []
            source_references = []
            current_length = 0

            # 获取文档名称映射
            document_names = await self._get_document_names(db, search_results)

            # 导入引用服务
            from app.services.citation_service import create_citation_service

            citation_service = create_citation_service()

            for result in search_results:
                content = result["content"]
                if not content:
                    continue

                # 检查长度限制
                if current_length + len(content) > max_context_length:
                    break

                # 根据内容类型格式化上下文
                content_type = result["content_type"]
                document_name = document_names.get(
                    result["document_id"], "Unknown Document"
                )
                page_info = (
                    f"第{result.get('page_number', '?')}页"
                    if result.get("page_number")
                    else ""
                )

                if content_type == "text":
                    formatted_content = (
                        f"【文本内容 - {document_name} {page_info}】\n{content}"
                    )
                elif content_type == "image":
                    formatted_content = (
                        f"【图片OCR文本 - {document_name} {page_info}】\n{content}"
                    )
                elif content_type == "table":
                    # 对于表格，尝试格式化显示
                    table_data = result.get("table_data", {})
                    if table_data and isinstance(table_data, dict):
                        formatted_content = f"【表格数据 - {document_name} {page_info}】\n{content}\n表格结构：{str(table_data)[:200]}..."
                    else:
                        formatted_content = (
                            f"【表格数据 - {document_name} {page_info}】\n{content}"
                        )
                elif content_type == "formula":
                    latex_content = result.get("latex_content", "")
                    formatted_content = f"【数学公式 - {document_name} {page_info}】\n公式描述：{content}"
                    if latex_content:
                        formatted_content += f"\nLaTeX格式：{latex_content}"
                elif content_type == "chart":
                    chart_type = result.get("chart_type", "")
                    associated_title = result.get("associated_title", "")
                    title = result.get("title", "")
                    series = result.get("series")
                    
                    # 优先使用关联标题（通常包含"图X"等信息）
                    chart_title_info = associated_title or title or "图表"
                    
                    formatted_content = f"【{chart_title_info} - {document_name} {page_info}】\n类型：{chart_type}\n"
                    if content:
                        formatted_content += f"摘要：{content}\n"
                    if series:
                        formatted_content += f"系列：{str(series)[:200]}..."
                    
                    logger.debug(
                        f"格式化图表内容: {chart_title_info}, 类型={chart_type}, "
                        f"页面={result.get('page_number')}"
                    )
                else:
                    formatted_content = f"【{content_type.upper()} - {document_name} {page_info}】\n{content}"

                # 添加到上下文
                context_parts.append(formatted_content)
                current_length += len(formatted_content)

                # 获取周围上下文
                surrounding_context = None
                if content_type == "text":
                    surrounding_context = (
                        await citation_service.get_surrounding_context(
                            db, str(result.get("id", "")), content_type, session_id
                        )
                    )

                # 创建增强的来源引用
                source_ref = citation_service.create_enhanced_source_reference(
                    result,
                    document_name,
                    str(result.get("id", "")),
                    surrounding_context,
                )
                source_references.append(source_ref)

            context = "\n\n".join(context_parts)
            logger.info(
                f"Built context with {len(context_parts)} parts, {len(context)} characters"
            )

            return context, source_references

        except Exception as e:
            logger.error(f"Failed to get document context: {e}")
            raise VectorServiceError(f"Failed to get context: {e}")

    async def delete_session_vectors(
        self, db: AsyncSession, session_id: str
    ) -> Dict[str, int]:
        """
        删除会话的所有向量数据

        Args:
            db: 数据库会话
            session_id: 会话ID

        Returns:
            删除统计信息
        """
        try:
            from app.crud.document import document_crud

            # 删除会话的所有文档数据（包括向量）
            delete_counts = await document_crud.delete_session_documents(db, session_id)

            logger.info(f"Deleted vectors for session {session_id}: {delete_counts}")
            return delete_counts

        except Exception as e:
            logger.error(f"Failed to delete session vectors: {e}")
            raise VectorServiceError(f"Failed to delete vectors: {e}")

    def _calculate_similarity_score(
        self, query_embedding: List[float], content_embedding: List[float]
    ) -> float:
        """
        计算相似度分数

        Args:
            query_embedding: 查询向量
            content_embedding: 内容向量

        Returns:
            相似度分数 (0-1)
        """
        try:
            similarity = self.vector_service.calculate_similarity(
                query_embedding, content_embedding
            )
            # 将余弦相似度从 [-1, 1] 转换为 [0, 1]
            return (similarity + 1) / 2
        except Exception:
            return 0.0

    async def _get_document_names(
        self, db: AsyncSession, search_results: List[Dict[str, Any]]
    ) -> Dict[UUID, str]:
        """
        获取文档ID到文档名的映射

        Args:
            db: 数据库会话
            search_results: 搜索结果

        Returns:
            文档ID到文档名的映射
        """
        try:
            from app.crud.document import document_crud
            from app.models.document import Document
            from sqlalchemy import select

            # 获取所有相关的文档ID
            document_ids = list(set(result["document_id"] for result in search_results))

            # 查询文档名称
            result = await db.execute(
                select(Document.id, Document.filename).where(
                    Document.id.in_(document_ids)
                )
            )
            documents = result.all()

            # 构建映射
            document_names = {doc.id: doc.filename for doc in documents}
            return document_names

        except Exception as e:
            logger.error(f"Failed to get document names: {e}")
            return {}


class VectorStorageError(Exception):
    """向量存储服务异常"""

    pass


# 创建向量存储服务实例的工厂函数
def create_vector_storage_service(
    vector_service: VectorService,
) -> VectorStorageService:
    """
    创建向量存储服务实例

    Args:
        vector_service: 向量生成服务实例

    Returns:
        向量存储服务实例
    """
    return VectorStorageService(vector_service)
