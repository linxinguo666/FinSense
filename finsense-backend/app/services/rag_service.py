"""
RAG (Retrieval-Augmented Generation) 服务
实现基于文档检索的智能问答功能
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.schemas.document import EnhancedRAGResponse, RAGResponse, SourceReference
from app.services.vector_storage_service import VectorStorageService

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    np = None

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

logger = logging.getLogger(__name__)


class RAGService:
    """RAG 服务类，处理检索增强生成"""

    def __init__(self, vector_storage_service: VectorStorageService):
        """
        初始化 RAG 服务

        Args:
            vector_storage_service: 向量存储服务实例
        """
        self.vector_storage = vector_storage_service

    def _expand_chart_query(self, query: str) -> str:
        """
        智能扩展包含图表引用的查询
        
        Args:
            query: 原始查询
            
        Returns:
            扩展后的查询
        """
        import re
        
        # 检测查询中是否包含"图X"等关键词
        chart_patterns = [
            (r"图\s*(\d+)", "图{}"),
            (r"Figure\s*(\d+)", "Figure {}"),
            (r"Fig\.\s*(\d+)", "Fig. {}"),
        ]
        
        for pattern, template in chart_patterns:
            match = re.search(pattern, query, re.IGNORECASE)
            if match:
                chart_num = match.group(1)
                # 扩展查询，包含更多关键词以提高匹配准确性
                expanded = f"{query} {template.format(chart_num)} 图表 折线图 柱状图 饼图 数据"
                return expanded
        
        return query

    async def generate_rag_response(
        self,
        db: AsyncSession,
        query: str,
        session_id: str,
        max_context_length: int = 4000,
        top_k: int = 5,
        similarity_threshold: float = 0.1,
        use_llm: bool = False,
    ) -> Optional[RAGResponse]:
        """
        生成基于文档检索的回答

        Args:
            db: 数据库会话
            query: 用户查询
            session_id: 会话ID
            max_context_length: 最大上下文长度
            top_k: 检索结果数量
            similarity_threshold: 相似度阈值
            use_llm: 是否使用大语言模型生成回答

        Returns:
            RAG 响应或 None（如果没有相关文档）
        """
        try:
            # 获取文档上下文
            context, source_references = await self.vector_storage.get_document_context(
                db=db,
                query=query,
                session_id=session_id,
                max_context_length=max_context_length,
                top_k=top_k,
            )

            # 如果没有找到相关文档，返回 None
            if not context or not source_references:
                logger.info(f"No relevant documents found for query: {query[:50]}...")
                return None

            # 检查相似度阈值
            search_results = await self.vector_storage.multi_modal_similarity_search(
                db, query, session_id, top_k=1
            )

            if (
                search_results
                and search_results[0]["similarity"] < similarity_threshold
            ):
                logger.info(
                    f"Similarity below threshold: {search_results[0]['similarity']}"
                )
                return None

            # 生成回答
            if use_llm:
                # 使用大语言模型生成回答
                answer = await self._generate_llm_answer(query, context)
            else:
                # 使用简单的上下文回答
                answer = self._generate_contextual_answer(
                    query, context, source_references
                )

            # 构建 RAG 响应
            rag_response = RAGResponse(answer=answer, sources=source_references)

            logger.info(f"Generated RAG response with {len(source_references)} sources")
            return rag_response

        except Exception as e:
            logger.error(f"Failed to generate RAG response: {e}")
            return None

    async def generate_enhanced_rag_response(
        self,
        db: AsyncSession,
        query: str,
        session_id: str,
        max_context_length: int = 4000,
        top_k: int = 5,
        similarity_threshold: float = 0.1,
        use_llm: bool = True,
        use_multimodal: bool = True,
    ) -> Optional["EnhancedRAGResponse"]:
        """
        生成增强的RAG响应，包含详细的引用和来源信息

        Args:
            db: 数据库会话
            query: 用户查询
            session_id: 会话ID
            max_context_length: 最大上下文长度
            top_k: 检索结果数量
            similarity_threshold: 相似度阈值
            use_llm: 是否使用大语言模型生成回答

        Returns:
            增强的RAG响应或None（如果没有相关文档）
        """
        try:
            # 智能扩展查询（如果查询中包含"图X"等关键词）
            expanded_query = self._expand_chart_query(query)
            logger.info(f"原始查询: '{query}', 扩展查询: '{expanded_query}'")
            
            # 获取文档上下文（使用扩展后的查询）
            context, source_references = await self.vector_storage.get_document_context(
                db=db,
                query=expanded_query,
                session_id=session_id,
                max_context_length=max_context_length,
                top_k=top_k,
            )

            # 如果没有找到相关文档，返回 None
            if not context or not source_references:
                logger.info(f"No relevant documents found for query: {query[:50]}...")
                return None

            # 检查相似度阈值
            search_results = await self.vector_storage.multi_modal_similarity_search(
                db, query, session_id, top_k=1
            )

            if (
                search_results
                and search_results[0]["similarity"] < similarity_threshold
            ):
                logger.info(
                    f"Similarity below threshold: {search_results[0]['similarity']}"
                )
                return None

            # 生成回答
            if use_llm:
                if use_multimodal:
                    # 使用多模态大语言模型生成回答（包含图片）
                    answer = await self._generate_multimodal_enhanced_answer(
                        db, query, context, source_references, session_id
                    )
                else:
                    # 使用大语言模型生成回答
                    answer = await self._generate_enhanced_llm_answer(
                        query, context, source_references
                    )
            else:
                # 使用简单的上下文回答
                answer = self._generate_contextual_answer(
                    query, context, source_references
                )

            # 使用引用服务创建增强响应
            from app.services.citation_service import create_citation_service

            citation_service = create_citation_service()

            enhanced_response = citation_service.create_enhanced_rag_response(
                answer, source_references, query
            )

            logger.info(
                f"Generated enhanced RAG response with {len(source_references)} sources"
            )
            return enhanced_response

        except Exception as e:
            logger.error(f"Failed to generate enhanced RAG response: {e}")
            return None

    async def _generate_llm_answer(self, query: str, context: str) -> str:
        """
        使用大语言模型生成回答

        Args:
            query: 用户查询
            context: 文档上下文

        Returns:
            生成的回答
        """
        try:
            # 构建提示词
            prompt = self._build_rag_prompt(query, context)

            # 调用OpenAI API
            if not OPENAI_AVAILABLE:
                logger.error("OpenAI client not available")
                return f"基于文档内容：\n\n{context[:500]}..."
                
            client = OpenAI(
                api_key="your-api-key-here",
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            )

            response = client.chat.completions.create(
                model="qwen-plus",
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": query},
                ],
                temperature=0.1,  # 降低随机性，提高准确性
                max_tokens=1000,
            )

            answer = response.choices[0].message.content
            logger.info("Generated LLM-based RAG answer")
            return answer

        except Exception as e:
            logger.error(f"Failed to generate LLM answer: {e}")
            # 降级到简单回答
            return f"基于文档内容：\n\n{context[:500]}..."

    async def _generate_enhanced_llm_answer(
        self, query: str, context: str, sources: List[SourceReference]
    ) -> str:
        """
        使用大语言模型生成增强的回答，包含更好的引用处理

        Args:
            query: 用户查询
            context: 文档上下文
            sources: 来源引用列表

        Returns:
            生成的回答
        """
        try:
            # 构建增强的提示词
            prompt = self._build_enhanced_rag_prompt(query, context, sources)

            # 调用OpenAI API
            if not OPENAI_AVAILABLE:
                logger.error("OpenAI client not available")
                return f"基于文档内容：\n\n{context[:500]}..."
                
            client = OpenAI(
                api_key="your-api-key-here",
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            )

            response = client.chat.completions.create(
                model="qwen-plus",
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": query},
                ],
                temperature=0.1,  # 降低随机性，提高准确性
                max_tokens=1200,
            )

            answer = response.choices[0].message.content
            logger.info("Generated enhanced LLM-based RAG answer")
            return answer

        except Exception as e:
            logger.error(f"Failed to generate enhanced LLM answer: {e}")
            # 降级到简单回答
            return f"基于文档内容：\n\n{context[:500]}..."

    async def check_document_availability(
        self, db: AsyncSession, session_id: str
    ) -> bool:
        """
        检查会话是否有可用的文档

        Args:
            db: 数据库会话
            session_id: 会话ID

        Returns:
            是否有可用文档
        """
        try:
            # 执行一个简单的搜索来检查是否有文档
            search_results = await self.vector_storage.multi_modal_similarity_search(
                db, "test", session_id, top_k=1
            )
            return len(search_results) > 0

        except Exception as e:
            logger.error(f"Failed to check document availability: {e}")
            return False

    async def get_document_summary(
        self, db: AsyncSession, session_id: str, max_chunks: int = 10
    ) -> Dict[str, any]:
        """
        获取会话文档的摘要信息

        Args:
            db: 数据库会话
            session_id: 会话ID
            max_chunks: 最大文本块数量

        Returns:
            文档摘要信息
        """
        try:
            # 获取各类型内容的数量 - 使用一个通用查询而不是空字符串
            search_results = await self.vector_storage.multi_modal_similarity_search(
                db, "文档内容", session_id, top_k=100  # 获取更多结果用于统计
            )

            # 统计各类型内容
            content_stats = {
                "text": 0,
                "image": 0,
                "table": 0,
                "formula": 0,
            }

            document_ids = set()
            for result in search_results:
                content_stats[result["content_type"]] += 1
                document_ids.add(result["document_id"])

            # 获取文档名称
            document_names = await self.vector_storage._get_document_names(
                db, search_results
            )

            summary = {
                "total_documents": len(document_ids),
                "document_names": list(document_names.values()),
                "content_statistics": content_stats,
                "total_chunks": len(search_results),
            }

            logger.info(f"Generated document summary for session {session_id}")
            return summary

        except Exception as e:
            logger.error(f"Failed to get document summary: {e}")
            return {
                "total_documents": 0,
                "document_names": [],
                "content_statistics": {"text": 0, "image": 0, "table": 0, "formula": 0},
                "total_chunks": 0,
            }

    async def search_specific_content_type(
        self,
        db: AsyncSession,
        query: str,
        session_id: str,
        content_type: str,
        top_k: int = 5,
    ) -> List[Dict[str, any]]:
        """
        搜索特定类型的内容

        Args:
            db: 数据库会话
            query: 查询文本
            session_id: 会话ID
            content_type: 内容类型 ('text', 'image', 'table', 'formula')
            top_k: 返回结果数量

        Returns:
            搜索结果列表
        """
        try:
            search_results = await self.vector_storage.multi_modal_similarity_search(
                db=db,
                query=query,
                session_id=session_id,
                top_k=top_k,
                content_types=[content_type],
            )

            logger.info(f"Found {len(search_results)} {content_type} results")
            return search_results

        except Exception as e:
            logger.error(f"Failed to search {content_type} content: {e}")
            return []

    def _build_rag_prompt(self, query: str, context: str) -> str:
        """
        构建 RAG 提示词

        Args:
            query: 用户查询
            context: 文档上下文

        Returns:
            构建的提示词
        """
        prompt = f"""你是一名专业的金融文档分析师。请基于以下文档内容回答用户问题。

文档内容：
{context}

用户问题：{query}

请基于上述文档内容回答问题，要求：
1. 回答必须基于提供的文档内容
2. 如果文档中没有相关信息，请明确说明
3. 在回答中引用具体的文档来源和页码
4. 保持回答的准确性和客观性
5. 对于表格数据，请准确引用数字和结构
6. 对于图片内容，请结合OCR文本进行分析
7. 对于公式，请解释其含义和应用场景"""

        return prompt

    def _build_enhanced_rag_prompt(
        self, query: str, context: str, sources: List[SourceReference]
    ) -> str:
        """
        构建增强的 RAG 提示词，包含详细的来源信息

        Args:
            query: 用户查询
            context: 文档上下文
            sources: 来源引用列表

        Returns:
            构建的增强提示词
        """
        # 统计来源信息
        doc_count = len(set(s.document_name for s in sources))
        content_types = list(set(s.content_type for s in sources))

        type_descriptions = {
            "text": "文本段落",
            "image": "图片OCR文字",
            "table": "表格数据",
            "formula": "数学公式",
        }

        content_type_desc = "、".join(
            [type_descriptions.get(ct, ct) for ct in content_types]
        )

        prompt = f"""你是一名专业的金融文档分析师。请基于以下文档内容回答用户问题。

当前检索到的信息来自 {doc_count} 个文档，包含 {content_type_desc} 等内容类型。

文档内容：
{context}

用户问题：{query}

请基于上述文档内容回答问题，要求：
1. 回答必须严格基于提供的文档内容，不要添加文档中没有的信息
2. 在回答中明确标注信息来源，格式如："根据《文档名》第X页的内容..."
3. 对于不同类型的内容，请分别处理：
   - 文本内容：直接引用相关段落
   - 图片内容：基于OCR提取的文字进行分析
   - 表格数据：准确引用数字和结构，保持数据完整性
   - 数学公式：解释公式含义和应用场景
4. 如果涉及多个文档的信息，请分别标注各自来源
5. 保持回答的准确性、客观性和完整性
6. 如果文档中的信息不足以完全回答问题，请明确说明哪些方面缺乏信息
7. 回答应该结构清晰，便于理解

请确保每个关键信息都有明确的来源标注。"""

        return prompt

    def _generate_contextual_answer(
        self, query: str, context: str, sources: List[SourceReference]
    ) -> str:
        """
        基于上下文生成回答（临时实现）

        Args:
            query: 用户查询
            context: 文档上下文
            sources: 来源引用

        Returns:
            生成的回答
        """
        # 这是一个临时实现，实际应该调用大模型API
        # 当前只是基于检索到的内容提供简单的回答

        if not context:
            return "抱歉，我在您上传的文档中没有找到相关信息来回答这个问题。"

        # 分析内容类型
        content_types = list(set(source.content_type for source in sources))
        type_descriptions = {
            "text": "文本内容",
            "image": "图片中的文字",
            "table": "表格数据",
            "formula": "数学公式",
        }

        found_types = [type_descriptions.get(ct, ct) for ct in content_types]

        answer_parts = [
            f"根据您上传的文档，我找到了以下相关信息（包含{', '.join(found_types)}）：",
            "",
            context[:1000] + ("..." if len(context) > 1000 else ""),
            "",
            f"以上信息来自 {len(set(s.document_name for s in sources))} 个文档的 {len(sources)} 个部分。",
        ]

        if len(sources) > 0:
            answer_parts.append(f"主要来源：{sources[0].document_name}")
            if sources[0].page_number:
                answer_parts.append(f"页码：第 {sources[0].page_number} 页")

        return "\n".join(answer_parts)

    async def get_related_content(
        self,
        db: AsyncSession,
        content_id: str,
        content_type: str,
        session_id: str,
        top_k: int = 3,
    ) -> List[Dict[str, any]]:
        """
        获取与特定内容相关的其他内容

        Args:
            db: 数据库会话
            content_id: 内容ID
            content_type: 内容类型
            session_id: 会话ID
            top_k: 返回结果数量

        Returns:
            相关内容列表
        """
        try:
            # 首先获取指定内容
            from uuid import UUID

            from sqlalchemy import select

            content_obj = None
            if content_type == "text":
                from app.models.document import DocumentChunk

                result = await db.execute(
                    select(DocumentChunk).where(
                        DocumentChunk.id == UUID(content_id),
                        DocumentChunk.session_id == session_id,
                    )
                )
                content_obj = result.scalar_one_or_none()
                if content_obj:
                    query_text = content_obj.content
            elif content_type == "image":
                from app.models.document import DocumentImage

                result = await db.execute(
                    select(DocumentImage).where(
                        DocumentImage.id == UUID(content_id),
                        DocumentImage.session_id == session_id,
                    )
                )
                content_obj = result.scalar_one_or_none()
                if content_obj:
                    query_text = content_obj.ocr_text or ""
            elif content_type == "table":
                from app.models.document import DocumentTable

                result = await db.execute(
                    select(DocumentTable).where(
                        DocumentTable.id == UUID(content_id),
                        DocumentTable.session_id == session_id,
                    )
                )
                content_obj = result.scalar_one_or_none()
                if content_obj:
                    query_text = content_obj.table_text or ""
            elif content_type == "formula":
                from app.models.document import DocumentFormula

                result = await db.execute(
                    select(DocumentFormula).where(
                        DocumentFormula.id == UUID(content_id),
                        DocumentFormula.session_id == session_id,
                    )
                )
                content_obj = result.scalar_one_or_none()
                if content_obj:
                    query_text = (
                        content_obj.text_description or content_obj.latex_content
                    )

            if not content_obj or not query_text:
                return []

            # 使用内容文本搜索相关内容
            related_results = await self.vector_storage.multi_modal_similarity_search(
                db=db,
                query=query_text,
                session_id=session_id,
                top_k=top_k + 1,  # +1 因为会包含自己
            )

            # 过滤掉自己
            filtered_results = [
                result
                for result in related_results
                if not (
                    result["content_type"] == content_type
                    and str(result["id"]) == content_id
                )
            ]

            return filtered_results[:top_k]

        except Exception as e:
            logger.error(f"Failed to get related content: {e}")
            return []

    async def generate_multimodal_rag_response(
        self,
        db: AsyncSession,
        query: str,
        session_id: str,
        max_context_length: int = 4000,
        top_k: int = 5,
        include_images: bool = True,
    ) -> Optional[Dict[str, any]]:
        """
        生成多模态RAG响应，包含图片、表格、公式等内容

        Args:
            db: 数据库会话
            query: 用户查询
            session_id: 会话ID
            max_context_length: 最大上下文长度
            top_k: 检索结果数量
            include_images: 是否包含图片内容

        Returns:
            多模态RAG响应
        """
        try:
            # 执行多模态搜索
            search_results = await self.vector_storage.multi_modal_similarity_search(
                db, query, session_id, top_k=top_k
            )

            if not search_results:
                return None

            # 分类处理不同类型的内容
            text_content = []
            image_content = []
            table_content = []
            formula_content = []
            chart_content = []
            source_references = []

            # 获取文档名称映射
            document_names = await self.vector_storage._get_document_names(
                db, search_results
            )

            for result in search_results:
                content_type = result["content_type"]
                document_name = document_names.get(
                    result["document_id"], "Unknown Document"
                )

                # 创建来源引用
                from app.services.citation_service import create_citation_service

                citation_service = create_citation_service()

                source_ref = citation_service.create_enhanced_source_reference(
                    result,
                    document_name,
                    str(result.get("id", "")),
                    None,  # surrounding_context
                )
                source_references.append(source_ref)

                # 根据内容类型分类
                if content_type == "text":
                    text_content.append(
                        {
                            "content": result["content"],
                            "source": f"{document_name} 第{result.get('page_number', '?')}页",
                        }
                    )
                elif content_type == "image" and include_images:
                    image_content.append(
                        {
                            "ocr_text": result["content"],
                            "image_path": result.get("image_path"),
                            "source": f"{document_name} 第{result.get('page_number', '?')}页",
                        }
                    )
                elif content_type == "table":
                    table_content.append(
                        {
                            "table_text": result["content"],
                            "table_data": result.get("table_data", {}),
                            "source": f"{document_name} 第{result.get('page_number', '?')}页",
                        }
                    )
                elif content_type == "formula":
                    formula_content.append(
                        {
                            "description": result["content"],
                            "latex": result.get("latex_content", ""),
                            "source": f"{document_name} 第{result.get('page_number', '?')}页",
                        }
                    )
                elif content_type == "chart":
                    chart_content.append(
                        {
                            "summary": result["content"],
                            "image_path": result.get("image_path"),
                            "chart_type": result.get("chart_type"),
                            "series": result.get("series"),
                            "data_points": result.get("data_points"),
                            "source": f"{document_name} 第{result.get('page_number', '?')}页",
                        }
                    )

            # 构建多模态上下文
            multimodal_context = self._build_multimodal_context(
                query, text_content, image_content, table_content, formula_content, chart_content
            )

            # 准备需要上传的图片（取最相关的若干张，去重）
            image_paths: List[str] = []
            if include_images and (image_content or chart_content):
                seen = set()
                for item in (image_content + chart_content):
                    path = item.get("image_path")
                    if not path or path in seen:
                        continue
                    seen.add(path)
                    image_paths.append(path)
                    if len(image_paths) >= 10:  # 限制最多上传10张，平衡时延与效果
                        break

            # 如果仍未达上限，从会话中补充“原始提取图片”（不依赖检索命中）
            if include_images:
                try:
                    remaining = max(0, 10 - len(image_paths))
                    if remaining > 0:
                        from app.models.document import DocumentImage

                        result = await db.execute(
                            select(DocumentImage)
                            .where(DocumentImage.session_id == session_id)
                            .order_by(DocumentImage.page_number)
                            .limit(20)
                        )
                        records = result.scalars().all()
                        for rec in records:
                            p = getattr(rec, "image_path", None)
                            if not p or p in seen:
                                continue
                            seen.add(p)
                            image_paths.append(p)
                            if len(image_paths) >= 10:
                                break
                except Exception as e:
                    logger.debug(f"Fallback add original images failed: {e}")

            # 生成回答（如果有图片则将图片一并上传到多模态模型）
            answer = await self._generate_multimodal_answer(
                query, multimodal_context, image_paths=image_paths if include_images else None
            )

            return {
                "answer": answer,
                "sources": [source.model_dump() for source in source_references],
                "content_types": {
                    "text": len(text_content),
                    "images": len(image_content),
                    "tables": len(table_content),
                    "formulas": len(formula_content),
                },
            }

        except Exception as e:
            logger.error(f"Failed to generate multimodal RAG response: {e}")
            return None

    def _build_multimodal_context(
        self,
        query: str,
        text_content: List[Dict],
        image_content: List[Dict],
        table_content: List[Dict],
        formula_content: List[Dict],
        chart_content: List[Dict],
    ) -> str:
        """
        构建多模态上下文

        Args:
            query: 用户查询
            text_content: 文本内容列表
            image_content: 图片内容列表
            table_content: 表格内容列表
            formula_content: 公式内容列表

        Returns:
            构建的多模态上下文
        """
        context_parts = []

        # 添加文本内容
        if text_content:
            context_parts.append("## 文档文本内容")
            for i, item in enumerate(text_content, 1):
                context_parts.append(f"### 文本片段 {i} ({item['source']})")
                context_parts.append(item["content"])

        # 添加图片OCR内容
        if image_content:
            context_parts.append("\n## 图片中的文字内容")
            for i, item in enumerate(image_content, 1):
                context_parts.append(f"### 图片 {i} ({item['source']})")
                context_parts.append(f"OCR提取的文字：{item['ocr_text']}")

        # 添加表格内容
        if table_content:
            context_parts.append("\n## 表格数据")
            for i, item in enumerate(table_content, 1):
                context_parts.append(f"### 表格 {i} ({item['source']})")
                context_parts.append(f"表格内容：{item['table_text']}")
                if item.get("table_data"):
                    context_parts.append(
                        f"结构化数据：{str(item['table_data'])[:300]}..."
                    )

        # 添加公式内容
        if formula_content:
            context_parts.append("\n## 数学公式")
            for i, item in enumerate(formula_content, 1):
                context_parts.append(f"### 公式 {i} ({item['source']})")
                context_parts.append(f"公式描述：{item['description']}")
                if item.get("latex"):
                    context_parts.append(f"LaTeX格式：{item['latex']}")

        # 添加图表内容
        if chart_content:
            context_parts.append("\n## 图表内容")
            for i, item in enumerate(chart_content, 1):
                context_parts.append(f"### 图表 {i} ({item['source']})")
                if item.get("chart_type"):
                    context_parts.append(f"图表类型：{item['chart_type']}")
                if item.get("summary"):
                    context_parts.append(f"摘要：{item['summary']}")
                if item.get("series"):
                    context_parts.append(f"系列：{str(item['series'])[:200]}...")

        return "\n\n".join(context_parts)

    async def _generate_multimodal_answer(
        self, query: str, context: str, image_paths: Optional[List[str]] = None
    ) -> str:
        """
        基于多模态上下文生成回答

        Args:
            query: 用户查询
            context: 多模态上下文

        Returns:
            生成的回答
        """
        try:
            system_prompt = f"""你是一名专业的金融文档分析师。请基于以下多模态文档内容回答用户问题。

文档内容包含文本、图片OCR文字、表格数据和数学公式。请综合分析这些信息来回答问题。

{context}

请确保：
1. 综合分析所有类型的内容（文本、图片、表格、公式）
2. 在回答中明确引用具体的来源和页码
3. 对于数据和数字，请保持准确性
4. 对于公式，请解释其含义和应用
5. 如果某些内容不相关，请说明原因
"""

            if not OPENAI_AVAILABLE:
                logger.error("OpenAI client not available")
                return f"基于文档的多模态内容分析：\n\n{context[:800]}..."

            client = OpenAI(
                api_key="your-api-key-here",
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            )

            # 如果提供了图片路径，则构造多模态消息并使用视觉模型
            if image_paths:
                try:
                    from app.services.vision_service import get_vision_service

                    vision_service = get_vision_service()
                    user_content = [{"type": "text", "text": query}]

                    added = 0
                    for p in image_paths:
                        try:
                            base64_image = vision_service.encode_image_to_base64(p)
                            user_content.append(
                                {
                                    "type": "image_url",
                                    "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"},
                                }
                            )
                            added += 1
                            if added >= 5:
                                break
                        except Exception as e:
                            logger.warning(f"Failed to encode image {p}: {e}")

                    response = client.chat.completions.create(
                        model="qwen-vl-plus",
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_content},
                        ],
                        temperature=0.1,
                        max_tokens=1500,
                    )

                    answer = response.choices[0].message.content
                    logger.info(
                        f"Generated multimodal RAG answer with {added} images attached"
                    )
                    return answer
                except Exception as e:
                    logger.warning(
                        f"Falling back to text-only generation due to image attach error: {e}"
                    )

            # 文本-only 回退
            response = client.chat.completions.create(
                model="qwen-plus",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": query},
                ],
                temperature=0.1,
                max_tokens=1500,
            )

            answer = response.choices[0].message.content
            logger.info("Generated text-only multimodal RAG answer")
            return answer

        except Exception as e:
            logger.error(f"Failed to generate multimodal answer: {e}")
            return f"基于文档的多模态内容分析：\n\n{context[:800]}..."

    async def _generate_multimodal_enhanced_answer(
        self,
        db: AsyncSession,
        query: str,
        context: str,
        sources: List[SourceReference],
        session_id: str,
    ) -> str:
        """
        使用多模态大语言模型生成增强的回答，包含图片和文本
        
        Args:
            db: 数据库会话
            query: 用户查询
            context: 文档上下文
            sources: 来源引用列表
            session_id: 会话ID
            
        Returns:
            生成的回答
        """
        try:
            # 获取相关图片
            image_sources = [s for s in sources if s.content_type in ("image", "chart")]
            
            # 导入vision服务
            from app.services.vision_service import get_vision_service
            vision_service = get_vision_service()
            
            # 构建多模态消息
            messages = []
            
            # 系统提示
            system_prompt = self._build_multimodal_enhanced_prompt(query, context, sources)
            messages.append({"role": "system", "content": system_prompt})
            
            # 用户消息（包含文本和图片）
            user_content = [{"type": "text", "text": query}]
            
            # 添加相关图片（支持原图和分割图）
            image_count = 0
            processed_images = set()  # 避免重复处理同一张图片
            
            for source in image_sources[:5]:  # 增加到5张图片的限制
                try:
                    # 获取图片的实际路径
                    image_path = await self._get_image_path_from_source(db, source, session_id)
                    if not image_path or not Path(image_path).exists():
                        continue
                        
                    # 避免重复处理
                    if image_path in processed_images:
                        continue
                    processed_images.add(image_path)
                    
                    # 尝试进行图片分割和处理
                    segmented_result = await self._process_image_with_segmentation(
                        image_path, source, session_id
                    )
                    
                    if segmented_result:
                        # 添加最相关的图片片段到请求中
                        for img_info in segmented_result:
                            if image_count >= 5:  # 总体限制
                                break
                                
                            img_path = img_info['image_path']
                            if Path(img_path).exists():
                                # 编码图片为base64
                                base64_image = vision_service.encode_image_to_base64(img_path)
                                user_content.append({
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:image/jpeg;base64,{base64_image}"
                                    }
                                })
                                image_count += 1
                                logger.debug(f"Added {img_info['type']} image: {img_path}")
                    else:
                        # 分割失败时使用原图
                        base64_image = vision_service.encode_image_to_base64(image_path)
                        user_content.append({
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            }
                        })
                        image_count += 1
                        logger.debug(f"Added original image to multimodal request: {image_path}")
                        
                except Exception as e:
                    logger.warning(f"Failed to add image {source.content_id}: {e}")
            
            messages.append({"role": "user", "content": user_content})
            
            # 调用多模态API
            if not OPENAI_AVAILABLE:
                logger.error("OpenAI client not available")
                return await self._generate_enhanced_llm_answer(query, context, sources)
                
            client = OpenAI(
                api_key="your-api-key-here",
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            )
            
            # 如果有图片，使用支持视觉的模型
            model = "qwen-vl-plus" if image_count > 0 else "qwen-plus"
            
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.1,
                max_tokens=1500,
            )
            
            answer = response.choices[0].message.content
            logger.info(f"Generated multimodal enhanced answer with {image_count} images")
            return answer
            
        except Exception as e:
            logger.error(f"Failed to generate multimodal enhanced answer: {e}")
            # 降级到普通文本回答
            return await self._generate_enhanced_llm_answer(query, context, sources)
            
    async def _get_image_path_from_source(
        self, db: AsyncSession, source: SourceReference, session_id: str
    ) -> Optional[str]:
        """
        从来源引用获取图片路径
        
        Args:
            db: 数据库会话
            source: 来源引用
            session_id: 会话ID
            
        Returns:
            图片路径或None
        """
        try:
            from uuid import UUID
            from sqlalchemy import select
            
            # 优先使用直接提供的image_path
            if source.image_path and Path(source.image_path).exists():
                logger.debug(f"Using direct image_path from source: {source.image_path}")
                return source.image_path
            
            # 如果没有直接的image_path，从数据库查询
            if source.content_type == "image":
                from app.models.document import DocumentImage
                result = await db.execute(
                    select(DocumentImage).where(
                        DocumentImage.id == UUID(source.chunk_id or source.content_id),
                        DocumentImage.session_id == session_id,
                    )
                )
                image_record = result.scalar_one_or_none()
                if image_record and image_record.image_path:
                    logger.debug(f"Retrieved image path from DB: {image_record.image_path}")
                    return image_record.image_path
                    
            elif source.content_type == "chart":
                from app.models.document import DocumentChart
                result = await db.execute(
                    select(DocumentChart).where(
                        DocumentChart.id == UUID(source.chunk_id or source.content_id),
                        DocumentChart.session_id == session_id,
                    )
                )
                chart_record = result.scalar_one_or_none()
                if chart_record and chart_record.image_path:
                    logger.info(f"检索到图表图片: {chart_record.image_path}, 类型: {chart_record.chart_type}")
                    return chart_record.image_path

            return None
            
        except Exception as e:
            logger.error(f"Failed to get image path for source {source.content_id}: {e}")
            return None
            
    def _build_multimodal_enhanced_prompt(
        self, query: str, context: str, sources: List[SourceReference]
    ) -> str:
        """
        构建多模态增强的提示词
        
        Args:
            query: 用户查询
            context: 文档上下文
            sources: 来源引用列表
            
        Returns:
            构建的多模态提示词
        """
        # 统计来源信息
        doc_count = len(set(s.document_name for s in sources))
        content_types = list(set(s.content_type for s in sources))
        image_count = len([s for s in sources if s.content_type == "image"])
        chart_count = len([s for s in sources if s.content_type == "chart"])
        
        # 统计图表类型
        chart_types = []
        if chart_count > 0:
            chart_types_set = set()
            for s in sources:
                if s.content_type == "chart" and s.chart_type:
                    chart_types_set.add(s.chart_type)
            chart_types = list(chart_types_set)
        
        type_descriptions = {
            "text": "文本段落",
            "image": "图片内容",
            "table": "表格数据", 
            "formula": "数学公式",
            "chart": "数据图表",
        }
        
        content_type_desc = "、".join(
            [type_descriptions.get(ct, ct) for ct in content_types]
        )
        
        # 添加图表类型说明
        chart_type_names = {
            "line_chart": "折线图",
            "bar_chart": "柱状图",
            "pie_chart": "饼图",
            "scatter_chart": "散点图",
        }
        chart_desc = ""
        if chart_types:
            chart_type_list = [chart_type_names.get(ct, ct) for ct in chart_types]
            chart_desc = f"\n- 包含 {chart_count} 个图表：{', '.join(chart_type_list)}"
        
        prompt = f"""你是一名专业的金融文档分析师，精通多模态文档分析和数据图表解读。请基于以下文档内容和提供的图表图片回答用户问题。

【数据来源信息】
- 检索到的信息来自 {doc_count} 个文档
- 内容类型包含：{content_type_desc}
{f"- 包含 {image_count} 张相关图片" if image_count > 0 else ""}{chart_desc}
{f"- 共 {image_count + chart_count} 张图片（已在下方显示）" if (image_count + chart_count) > 0 else ""}

【文档文本内容】
{context}

【用户问题】
{query}

【分析要求】
请基于上述文档内容和提供的图表/图片进行综合分析，严格遵循以下要求：

1. **多模态综合分析**
   - 将文本内容与图表/图片信息进行交叉验证和综合分析
   - 识别图文之间的关联性和互补性
   - 如发现图文不一致，请明确指出并分析可能原因

2. **图表深度解读**（重点）
   - **识别图表类型**：明确指出是折线图、柱状图、饼图还是散点图等
   - **标题和坐标轴**：准确读取图表标题、X轴标签、Y轴标签
   - **数据提取**：精确提取图表中的关键数据点、数值、比例等
   - **趋势分析**：分析数据趋势、变化规律、峰值谷值等特征
   - **业务解读**：结合上下文解释图表的业务含义和实际意义
   - **细节关注**：注意图例、数据标签、单位、数据来源等辅助信息

3. **精确来源标注**
   - 文本信息：标注为"根据《文档名》第X页文本内容..."
   - 图表信息：标注为"根据《文档名》第X页[图表类型]显示..." （如"折线图显示"、"柱状图显示"）
   - 图片信息：标注为"根据《文档名》第X页图片显示..."
   - 综合信息：标注为"综合《文档名》第X页的文本和图表信息..."

4. **内容类型专业处理**
   - 文本段落：直接引用关键段落，保持原文准确性
   - 图片内容：重点分析视觉数据、图表趋势、关键指标
   - 表格数据：准确引用具体数值，保持结构完整
   - 数学公式：解释公式含义、应用场景和计算逻辑

5. **回答结构优化**
   - 开头简述问题核心答案
   - 按信息来源分段详细展开
   - 结尾进行综合总结和分析结论
   - 如有不确定信息，明确说明

6. **专业性要求**
   - 使用专业的金融术语和分析框架
   - 保持客观、准确的分析态度
   - 避免超出文档范围的推测
   - 对数据的解读要基于专业判断

请确保回答既专业又易懂，特别注重图片信息的准确提取和深度分析。"""

        return prompt

    async def _process_image_with_segmentation(
        self, image_path: str, source: SourceReference, session_id: str
    ) -> Optional[List[Dict[str, any]]]:
        """
        对图片进行智能分割，提取图表和重要区域
        
        Args:
            image_path: 图片路径
            source: 来源引用
            session_id: 会话ID
            
        Returns:
            分割后的图片信息列表，或None如果分割失败
        """
        try:
            # 检查必要的依赖
            if not NUMPY_AVAILABLE:
                logger.warning("numpy not available for image segmentation")
                return None
                
            try:
                from PIL import Image, ImageFilter, ImageDraw
                PIL_AVAILABLE = True
            except ImportError:
                logger.warning("PIL not available for image segmentation")
                return None
            
            # 导入图片处理服务
            from app.services.image_processor import get_image_processor
            image_processor = get_image_processor()
            
            if not image_processor.is_available():
                logger.warning("Image processor not available for segmentation")
                return None
                
            # 打开原图
            with Image.open(image_path) as img:
                # 转换为RGB模式
                if img.mode != 'RGB':
                    img = img.convert('RGB')
                
                # 获取图片尺寸
                width, height = img.size
                
                # 如果图片太小，不进行分割
                if width < 800 or height < 600:
                    logger.debug(f"Image too small for segmentation: {width}x{height}")
                    return None
                
                # 检测图表区域
                chart_regions = await self._detect_chart_regions(img, image_path)
                
                if not chart_regions:
                    logger.debug("No chart regions detected")
                    return None
                
                # 生成分割图片
                segmented_images = []
                base_name = Path(image_path).stem
                segment_dir = Path(image_path).parent / f"{base_name}_segments"
                segment_dir.mkdir(exist_ok=True)
                
                for i, region in enumerate(chart_regions):
                    try:
                        # 提取区域
                        x, y, w, h = region['bbox']
                        # 添加边距
                        margin = 20
                        x = max(0, x - margin)
                        y = max(0, y - margin)
                        w = min(width - x, w + 2 * margin)
                        h = min(height - y, h + 2 * margin)
                        
                        # 裁剪图片
                        cropped = img.crop((x, y, x + w, y + h))
                        
                        # 保存分割图片
                        segment_filename = f"{base_name}_segment_{i}_{region['type']}.png"
                        segment_path = segment_dir / segment_filename
                        cropped.save(segment_path, 'PNG', quality=95)
                        
                        # 评估图片质量和内容
                        quality_score = await self._evaluate_segment_quality(
                            str(segment_path), region
                        )
                        
                        if quality_score > 0.3:  # 质量阈值
                            segmented_images.append({
                                'image_path': str(segment_path),
                                'type': region['type'],
                                'confidence': region['confidence'],
                                'quality_score': quality_score,
                                'bbox': (x, y, w, h),
                                'description': region.get('description', ''),
                            })
                        
                    except Exception as e:
                        logger.warning(f"Failed to process region {i}: {e}")
                        continue
                
                # 按质量分数和相关性排序
                segmented_images.sort(
                    key=lambda x: (x['quality_score'] * x['confidence']), 
                    reverse=True
                )
                
                logger.info(f"Segmented image into {len(segmented_images)} regions")
                return segmented_images[:3]  # 返回最好的3个片段
                
        except Exception as e:
            logger.error(f"Image segmentation failed for {image_path}: {e}")
            return None
    
    async def _detect_chart_regions(
        self, img, image_path: str
    ) -> List[Dict[str, any]]:
        """
        检测图片中的图表区域
        
        Args:
            img: PIL图片对象
            image_path: 图片路径
            
        Returns:
            检测到的图表区域列表
        """
        try:
            from PIL import ImageFilter, ImageOps
            
            # 转换为灰度图进行分析
            gray = img.convert('L')
            width, height = img.size
            
            # 使用边缘检测找到潜在的图表区域
            edges = gray.filter(ImageFilter.FIND_EDGES)
            
            # 转换为numpy数组进行处理
            img_array = np.array(gray)
            edges_array = np.array(edges)
            
            regions = []
            
            # 检测可能的图表类型
            chart_types = [
                self._detect_bar_charts(img_array, edges_array),
                self._detect_line_charts(img_array, edges_array),
                self._detect_pie_charts(img_array, edges_array),
                self._detect_table_regions(img_array, edges_array),
                self._detect_text_blocks(img_array, edges_array),
            ]
            
            # 合并所有检测结果
            for chart_type_regions in chart_types:
                regions.extend(chart_type_regions)
            
            # 去除重叠区域
            regions = self._remove_overlapping_regions(regions)
            
            # 过滤太小的区域
            min_area = (width * height) * 0.05  # 至少占图片5%的面积
            regions = [r for r in regions if r['bbox'][2] * r['bbox'][3] > min_area]
            
            return regions
            
        except Exception as e:
            logger.error(f"Chart region detection failed: {e}")
            return []
    
    def _detect_bar_charts(self, img_array, edges_array) -> List[Dict]:
        """检测柱状图区域"""
        regions = []
        try:
            if not NUMPY_AVAILABLE:
                return regions
            height, width = img_array.shape
            
            # 查找垂直线条模式（柱状图特征）
            # 简化实现：检测连续的垂直边缘
            vertical_edges = np.sum(edges_array, axis=0)
            
            # 找到边缘密集的区域
            threshold = np.mean(vertical_edges) + np.std(vertical_edges)
            potential_regions = np.where(vertical_edges > threshold)[0]
            
            if len(potential_regions) > 0:
                # 聚类连续的区域
                start = potential_regions[0]
                for i in range(1, len(potential_regions)):
                    if potential_regions[i] - potential_regions[i-1] > 50:
                        # 发现新区域
                        end = potential_regions[i-1]
                        if end - start > 100:  # 最小宽度
                            regions.append({
                                'bbox': (start, 0, end - start, height),
                                'type': 'bar_chart',
                                'confidence': 0.7,
                                'description': '检测到柱状图区域'
                            })
                        start = potential_regions[i]
                
                # 处理最后一个区域
                end = potential_regions[-1]
                if end - start > 100:
                    regions.append({
                        'bbox': (start, 0, end - start, height),
                        'type': 'bar_chart',
                        'confidence': 0.7,
                        'description': '检测到柱状图区域'
                    })
            
        except Exception as e:
            logger.debug(f"Bar chart detection error: {e}")
            
        return regions
    
    def _detect_line_charts(self, img_array, edges_array) -> List[Dict]:
        """检测折线图区域"""
        regions = []
        try:
            if not NUMPY_AVAILABLE:
                return regions
            height, width = img_array.shape
            
            # 查找对角线和曲线模式
            # 简化实现：检测中等强度的边缘区域
            edge_density = np.sum(edges_array, axis=1)
            
            # 找到边缘密度适中的水平区域（可能包含折线图）
            threshold = np.percentile(edge_density, 75)
            potential_rows = np.where(edge_density > threshold)[0]
            
            if len(potential_rows) > height * 0.2:  # 至少占20%的高度
                start_row = np.min(potential_rows)
                end_row = np.max(potential_rows)
                
                regions.append({
                    'bbox': (0, start_row, width, end_row - start_row),
                    'type': 'line_chart',
                    'confidence': 0.6,
                    'description': '检测到折线图区域'
                })
            
        except Exception as e:
            logger.debug(f"Line chart detection error: {e}")
            
        return regions
    
    def _detect_pie_charts(self, img_array, edges_array) -> List[Dict]:
        """检测饼图区域"""
        regions = []
        try:
            if not NUMPY_AVAILABLE:
                return regions
            height, width = img_array.shape
            
            # 查找圆形或扇形模式
            # 简化实现：检测边缘密度高且分布相对均匀的区域
            center_x, center_y = width // 2, height // 2
            
            # 检查中心区域的边缘密度
            margin = min(width, height) // 4
            roi_edges = edges_array[
                max(0, center_y - margin):min(height, center_y + margin),
                max(0, center_x - margin):min(width, center_x + margin)
            ]
            
            if np.sum(roi_edges) > np.sum(edges_array) * 0.3:  # 中心区域包含大量边缘
                regions.append({
                    'bbox': (center_x - margin, center_y - margin, 2 * margin, 2 * margin),
                    'type': 'pie_chart',
                    'confidence': 0.5,
                    'description': '检测到饼图区域'
                })
                
        except Exception as e:
            logger.debug(f"Pie chart detection error: {e}")
            
        return regions
    
    def _detect_table_regions(self, img_array, edges_array) -> List[Dict]:
        """检测表格区域"""
        regions = []
        try:
            if not NUMPY_AVAILABLE:
                return regions
            height, width = img_array.shape
            
            # 查找网格模式（表格特征）
            # 检测水平和垂直线条
            horizontal_edges = np.sum(edges_array, axis=1)
            vertical_edges = np.sum(edges_array, axis=0)
            
            # 寻找重复的水平线模式
            h_threshold = np.percentile(horizontal_edges, 90)
            v_threshold = np.percentile(vertical_edges, 90)
            
            h_lines = np.where(horizontal_edges > h_threshold)[0]
            v_lines = np.where(vertical_edges > v_threshold)[0]
            
            # 如果同时有多条水平和垂直线，可能是表格
            if len(h_lines) >= 3 and len(v_lines) >= 3:
                min_x = np.min(v_lines)
                max_x = np.max(v_lines)
                min_y = np.min(h_lines)
                max_y = np.max(h_lines)
                
                regions.append({
                    'bbox': (min_x, min_y, max_x - min_x, max_y - min_y),
                    'type': 'table',
                    'confidence': 0.8,
                    'description': '检测到表格区域'
                })
                
        except Exception as e:
            logger.debug(f"Table detection error: {e}")
            
        return regions
    
    def _detect_text_blocks(self, img_array, edges_array) -> List[Dict]:
        """检测主要文本块区域"""
        regions = []
        try:
            if not NUMPY_AVAILABLE:
                return regions
            height, width = img_array.shape
            
            # 寻找文本密集区域
            # 文本区域通常有中等密度的边缘
            block_size = 50
            
            for y in range(0, height - block_size, block_size):
                for x in range(0, width - block_size, block_size):
                    block = edges_array[y:y+block_size, x:x+block_size]
                    edge_density = np.sum(block) / (block_size * block_size)
                    
                    # 文本区域的边缘密度应该在一个合理范围内
                    if 20 < edge_density < 100:
                        regions.append({
                            'bbox': (x, y, block_size, block_size),
                            'type': 'text_block',
                            'confidence': 0.4,
                            'description': '检测到文本区域'
                        })
            
            # 合并相邻的文本块
            regions = self._merge_adjacent_regions(regions, 'text_block')
            
        except Exception as e:
            logger.debug(f"Text block detection error: {e}")
            
        return regions
    
    def _remove_overlapping_regions(self, regions: List[Dict]) -> List[Dict]:
        """移除重叠的区域，保留置信度更高的"""
        if not regions:
            return []
            
        # 按置信度排序
        regions.sort(key=lambda x: x['confidence'], reverse=True)
        
        filtered = []
        for region in regions:
            overlap = False
            x1, y1, w1, h1 = region['bbox']
            
            for existing in filtered:
                x2, y2, w2, h2 = existing['bbox']
                
                # 计算重叠面积
                overlap_x = max(0, min(x1 + w1, x2 + w2) - max(x1, x2))
                overlap_y = max(0, min(y1 + h1, y2 + h2) - max(y1, y2))
                overlap_area = overlap_x * overlap_y
                
                # 如果重叠超过30%，认为是重叠区域
                region_area = w1 * h1
                existing_area = w2 * h2
                
                if overlap_area > 0.3 * min(region_area, existing_area):
                    overlap = True
                    break
            
            if not overlap:
                filtered.append(region)
                
        return filtered
    
    def _merge_adjacent_regions(self, regions: List[Dict], region_type: str) -> List[Dict]:
        """合并相邻的同类型区域"""
        if not regions:
            return []
            
        same_type_regions = [r for r in regions if r['type'] == region_type]
        other_regions = [r for r in regions if r['type'] != region_type]
        
        if len(same_type_regions) <= 1:
            return regions
            
        # 简化的合并逻辑：合并水平或垂直相邻的区域
        merged = []
        used = set()
        
        for i, region1 in enumerate(same_type_regions):
            if i in used:
                continue
                
            x1, y1, w1, h1 = region1['bbox']
            merged_bbox = [x1, y1, x1 + w1, y1 + h1]  # [min_x, min_y, max_x, max_y]
            
            for j, region2 in enumerate(same_type_regions[i+1:], i+1):
                if j in used:
                    continue
                    
                x2, y2, w2, h2 = region2['bbox']
                
                # 检查是否相邻（距离小于50像素）
                if (abs(x1 + w1 - x2) < 50 or abs(x2 + w2 - x1) < 50 or
                    abs(y1 + h1 - y2) < 50 or abs(y2 + h2 - y1) < 50):
                    
                    # 合并边界框
                    merged_bbox[0] = min(merged_bbox[0], x2)
                    merged_bbox[1] = min(merged_bbox[1], y2)
                    merged_bbox[2] = max(merged_bbox[2], x2 + w2)
                    merged_bbox[3] = max(merged_bbox[3], y2 + h2)
                    used.add(j)
            
            merged.append({
                'bbox': (merged_bbox[0], merged_bbox[1], 
                        merged_bbox[2] - merged_bbox[0], 
                        merged_bbox[3] - merged_bbox[1]),
                'type': region_type,
                'confidence': region1['confidence'],
                'description': f'合并的{region_type}区域'
            })
            used.add(i)
        
        return merged + other_regions
    
    async def _evaluate_segment_quality(
        self, segment_path: str, region: Dict[str, any]
    ) -> float:
        """
        评估分割图片的质量和相关性
        
        Args:
            segment_path: 分割图片路径
            region: 区域信息
            
        Returns:
            质量分数 (0-1)
        """
        try:
            try:
                from PIL import Image
            except ImportError:
                logger.warning("PIL not available for segment quality evaluation")
                return 0.0
            
            # 基础质量检查
            with Image.open(segment_path) as img:
                width, height = img.size
                
                # 尺寸评分
                min_size = 100
                max_size = 1500
                size_score = 1.0
                
                if width < min_size or height < min_size:
                    size_score = 0.1
                elif width > max_size or height > max_size:
                    size_score = 0.8
                
                # 宽高比评分
                aspect_ratio = width / height
                aspect_score = 1.0
                
                if aspect_ratio < 0.2 or aspect_ratio > 5.0:
                    aspect_score = 0.3
                
                # 内容类型评分
                content_score = {
                    'bar_chart': 0.9,
                    'line_chart': 0.9,
                    'pie_chart': 0.8,
                    'table': 0.95,
                    'text_block': 0.6,
                }.get(region['type'], 0.5)
                
                # 综合评分
                quality_score = (size_score * 0.3 + 
                               aspect_score * 0.2 + 
                               content_score * 0.3 + 
                               region['confidence'] * 0.2)
                
                return min(1.0, max(0.0, quality_score))
                
        except Exception as e:
            logger.warning(f"Quality evaluation failed for {segment_path}: {e}")
            return 0.0


class RAGServiceError(Exception):
    """RAG 服务异常"""

    pass


# 创建 RAG 服务实例的工厂函数
def create_rag_service(vector_storage_service: VectorStorageService) -> RAGService:
    """
    创建 RAG 服务实例

    Args:
        vector_storage_service: 向量存储服务实例

    Returns:
        RAG 服务实例
    """
    return RAGService(vector_storage_service)
