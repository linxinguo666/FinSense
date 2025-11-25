"""
引用和来源追踪服务
实现文档来源信息记录、引用片段提取和多文档来源标注功能
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from app.schemas.document import (
    CitationInfo,
    DocumentSourceSummary,
    EnhancedRAGResponse,
    SourceReference,
)
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class CitationService:
    """引用和来源追踪服务类"""

    def __init__(self):
        """初始化引用服务"""
        self.citation_counter = 0

    def create_enhanced_source_reference(
        self,
        search_result: Dict[str, Any],
        document_name: str,
        chunk_id: Optional[str] = None,
        surrounding_context: Optional[str] = None,
    ) -> SourceReference:
        """
        创建增强的来源引用

        Args:
            search_result: 搜索结果数据
            document_name: 文档名称
            chunk_id: 内容块ID
            surrounding_context: 周围上下文

        Returns:
            增强的来源引用对象
        """
        content = search_result.get("content", "")
        content_preview = content[:150] + "..." if len(content) > 150 else content

        # 提取特定内容类型的额外信息
        extra_info = {}
        content_type = search_result.get("content_type", "text")

        if content_type == "image":
            extra_info["image_path"] = search_result.get("image_path")
        elif content_type == "table":
            extra_info["table_data"] = search_result.get("table_data")
        elif content_type == "formula":
            extra_info["latex_content"] = search_result.get("latex_content")
        elif content_type == "chart":
            # 图表特有信息
            extra_info["image_path"] = search_result.get("image_path")
            extra_info["chart_type"] = search_result.get("chart_type")
            extra_info["chart_title"] = search_result.get("title")
            extra_info["x_axis_label"] = search_result.get("x_axis_label")
            extra_info["y_axis_label"] = search_result.get("y_axis_label")
            extra_info["series"] = search_result.get("series")
            extra_info["data_points"] = search_result.get("data_points")

        return SourceReference(
            document_id=str(search_result.get("document_id", "")),
            document_name=document_name,
            page_number=search_result.get("page_number"),
            content_type=content_type,
            content=content,
            content_preview=content_preview,
            position=search_result.get("position", {}),
            similarity_score=search_result.get("similarity"),
            chunk_id=chunk_id or str(search_result.get("id", "")),
            paragraph_index=search_result.get("paragraph_index"),
            surrounding_context=surrounding_context,
            **extra_info,
        )

    def generate_citations_from_sources(
        self, sources: List[SourceReference]
    ) -> List[CitationInfo]:
        """
        从来源引用生成引用信息

        Args:
            sources: 来源引用列表

        Returns:
            引用信息列表
        """
        citations = []
        self.citation_counter = 0

        for source in sources:
            self.citation_counter += 1
            citation_id = f"cite_{self.citation_counter}"

            # 提取引用文本（取内容的关键部分）
            quoted_text = self._extract_key_quote(source.content)

            citation = CitationInfo(
                citation_id=citation_id,
                document_name=source.document_name,
                page_number=source.page_number,
                content_type=source.content_type,
                quoted_text=quoted_text,
                context_before=self._extract_context_before(source),
                context_after=self._extract_context_after(source),
            )
            citations.append(citation)

        return citations

    def create_document_summaries(
        self, sources: List[SourceReference]
    ) -> List[DocumentSourceSummary]:
        """
        创建文档来源摘要

        Args:
            sources: 来源引用列表

        Returns:
            文档来源摘要列表
        """
        # 按文档分组统计
        doc_stats = {}

        for source in sources:
            doc_id = source.document_id
            doc_name = source.document_name

            if doc_id not in doc_stats:
                doc_stats[doc_id] = {
                    "document_name": doc_name,
                    "document_id": doc_id,
                    "total_citations": 0,
                    "content_types": set(),
                    "pages": set(),
                }

            doc_stats[doc_id]["total_citations"] += 1
            doc_stats[doc_id]["content_types"].add(source.content_type)
            if source.page_number:
                doc_stats[doc_id]["pages"].add(source.page_number)

        # 创建摘要对象
        summaries = []
        for doc_id, stats in doc_stats.items():
            # 生成页码范围字符串
            pages = sorted(list(stats["pages"]))
            if pages:
                if len(pages) == 1:
                    page_range = f"第{pages[0]}页"
                elif len(pages) == 2:
                    page_range = f"第{pages[0]}-{pages[1]}页"
                else:
                    page_range = f"第{pages[0]}-{pages[-1]}页等{len(pages)}页"
            else:
                page_range = None

            summary = DocumentSourceSummary(
                document_name=stats["document_name"],
                document_id=doc_id,
                total_citations=stats["total_citations"],
                content_types_used=list(stats["content_types"]),
                page_range=page_range,
            )
            summaries.append(summary)

        # 按引用次数排序
        summaries.sort(key=lambda x: x.total_citations, reverse=True)
        return summaries

    def format_answer_with_citations(
        self, answer: str, citations: List[CitationInfo]
    ) -> str:
        """
        在回答中添加引用标记

        Args:
            answer: 原始回答
            citations: 引用信息列表

        Returns:
            带引用标记的回答
        """
        if not citations:
            return answer

        # 为每个引用创建标记
        citation_markers = {}
        for i, citation in enumerate(citations, 1):
            marker = f"[{i}]"
            citation_markers[citation.citation_id] = marker

        # 尝试在回答中插入引用标记
        # 这里使用简单的策略：在相关内容后添加引用
        formatted_answer = answer

        # 在答案末尾添加引用列表
        if citations:
            formatted_answer += "\n\n**参考来源：**\n"
            for i, citation in enumerate(citations, 1):
                page_info = (
                    f"第{citation.page_number}页" if citation.page_number else ""
                )
                content_type_map = {
                    "text": "文本",
                    "image": "图片",
                    "table": "表格",
                    "formula": "公式",
                }
                content_type_desc = content_type_map.get(
                    citation.content_type, citation.content_type
                )

                formatted_answer += f"[{i}] {citation.document_name}"
                if page_info:
                    formatted_answer += f" {page_info}"
                formatted_answer += f" ({content_type_desc})\n"

                # 添加引用的具体内容
                if citation.quoted_text:
                    quoted = citation.quoted_text[:100] + (
                        "..." if len(citation.quoted_text) > 100 else ""
                    )
                    formatted_answer += f'    "{quoted}"\n'

        return formatted_answer

    def calculate_confidence_score(
        self, sources: List[SourceReference], query: str
    ) -> float:
        """
        计算回答的置信度分数

        Args:
            sources: 来源引用列表
            query: 用户查询

        Returns:
            置信度分数 (0-1)
        """
        if not sources:
            return 0.0

        # 基于多个因素计算置信度
        factors = []

        # 1. 平均相似度分数
        similarities = [
            s.similarity_score for s in sources if s.similarity_score is not None
        ]
        if similarities:
            avg_similarity = sum(similarities) / len(similarities)
            factors.append(avg_similarity)

        # 2. 来源数量因子（更多来源通常意味着更高置信度，但有上限）
        source_count_factor = min(len(sources) / 5.0, 1.0)
        factors.append(source_count_factor)

        # 3. 内容类型多样性因子
        content_types = set(s.content_type for s in sources)
        diversity_factor = min(len(content_types) / 4.0, 1.0)
        factors.append(diversity_factor)

        # 4. 文档覆盖度因子
        unique_docs = set(s.document_id for s in sources)
        doc_coverage_factor = min(len(unique_docs) / 3.0, 1.0)
        factors.append(doc_coverage_factor)

        # 计算加权平均
        if factors:
            # 相似度权重最高
            weights = [0.4, 0.25, 0.2, 0.15]
            confidence = sum(f * w for f, w in zip(factors, weights))
            return min(confidence, 1.0)

        return 0.5  # 默认中等置信度

    def create_enhanced_rag_response(
        self,
        answer: str,
        sources: List[SourceReference],
        query: str,
    ) -> EnhancedRAGResponse:
        """
        创建增强的RAG响应

        Args:
            answer: 生成的回答
            sources: 来源引用列表
            query: 用户查询

        Returns:
            增强的RAG响应对象
        """
        # 生成引用信息
        citations = self.generate_citations_from_sources(sources)

        # 创建文档摘要
        document_summaries = self.create_document_summaries(sources)

        # 格式化带引用的回答
        answer_with_citations = self.format_answer_with_citations(answer, citations)

        # 计算置信度
        confidence_score = self.calculate_confidence_score(sources, query)

        return EnhancedRAGResponse(
            answer=answer,
            answer_with_citations=answer_with_citations,
            sources=sources,
            citations=citations,
            document_summaries=document_summaries,
            total_sources_used=len(sources),
            confidence_score=confidence_score,
        )

    async def get_surrounding_context(
        self,
        db: AsyncSession,
        content_id: str,
        content_type: str,
        session_id: str,
        context_window: int = 2,
    ) -> Optional[str]:
        """
        获取内容周围的上下文

        Args:
            db: 数据库会话
            content_id: 内容ID
            content_type: 内容类型
            session_id: 会话ID
            context_window: 上下文窗口大小

        Returns:
            周围上下文文本
        """
        try:
            if content_type != "text":
                return None

            from uuid import UUID

            from app.models.document import DocumentChunk
            from sqlalchemy import and_, select

            # 获取当前内容块
            result = await db.execute(
                select(DocumentChunk).where(
                    and_(
                        DocumentChunk.id == UUID(content_id),
                        DocumentChunk.session_id == session_id,
                    )
                )
            )
            current_chunk = result.scalar_one_or_none()

            if not current_chunk:
                return None

            # 获取同一文档中相邻的内容块
            result = await db.execute(
                select(DocumentChunk)
                .where(
                    and_(
                        DocumentChunk.document_id == current_chunk.document_id,
                        DocumentChunk.session_id == session_id,
                        DocumentChunk.page_number == current_chunk.page_number,
                    )
                )
                .order_by(DocumentChunk.paragraph_index)
            )
            chunks = result.scalars().all()

            # 找到当前块的位置
            current_index = None
            for i, chunk in enumerate(chunks):
                if chunk.id == current_chunk.id:
                    current_index = i
                    break

            if current_index is None:
                return None

            # 提取上下文
            start_index = max(0, current_index - context_window)
            end_index = min(len(chunks), current_index + context_window + 1)

            context_chunks = chunks[start_index:end_index]
            context_texts = [chunk.content for chunk in context_chunks]

            return " ... ".join(context_texts)

        except Exception as e:
            logger.error(f"Failed to get surrounding context: {e}")
            return None

    def _extract_key_quote(self, content: str, max_length: int = 100) -> str:
        """
        从内容中提取关键引用

        Args:
            content: 内容文本
            max_length: 最大长度

        Returns:
            关键引用文本
        """
        if not content:
            return ""

        # 移除多余的空白字符
        cleaned_content = re.sub(r"\s+", " ", content.strip())

        # 如果内容较短，直接返回
        if len(cleaned_content) <= max_length:
            return cleaned_content

        # 尝试在句号处截断
        sentences = cleaned_content.split("。")
        if len(sentences) > 1 and len(sentences[0]) <= max_length:
            return sentences[0] + "。"

        # 否则简单截断
        return cleaned_content[:max_length] + "..."

    def _extract_context_before(self, source: SourceReference) -> Optional[str]:
        """
        提取引用前的上下文

        Args:
            source: 来源引用

        Returns:
            引用前的上下文
        """
        if not source.surrounding_context:
            return None

        # 简单实现：取周围上下文的前半部分
        context_parts = source.surrounding_context.split(" ... ")
        if len(context_parts) > 1:
            return context_parts[0]

        return None

    def _extract_context_after(self, source: SourceReference) -> Optional[str]:
        """
        提取引用后的上下文

        Args:
            source: 来源引用

        Returns:
            引用后的上下文
        """
        if not source.surrounding_context:
            return None

        # 简单实现：取周围上下文的后半部分
        context_parts = source.surrounding_context.split(" ... ")
        if len(context_parts) > 2:
            return context_parts[-1]

        return None


class CitationServiceError(Exception):
    """引用服务异常"""

    pass


# 创建引用服务实例的工厂函数
def create_citation_service() -> CitationService:
    """
    创建引用服务实例

    Returns:
        引用服务实例
    """
    return CitationService()
