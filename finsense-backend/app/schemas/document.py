"""
文档相关的 Pydantic 模式定义
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class DocumentBase(BaseModel):
    """文档基础模式"""

    session_id: str = Field(..., description="会话ID")
    filename: str = Field(..., description="文件名")
    file_type: str = Field(..., description="文件类型")


class DocumentCreate(DocumentBase):
    """创建文档的模式"""

    file_path: str = Field(..., description="文件路径")
    file_size: int = Field(..., description="文件大小（字节）")
    total_pages: Optional[int] = Field(None, description="总页数")


class DocumentUpdate(BaseModel):
    """更新文档的模式"""

    processing_status: Optional[str] = Field(None, description="处理状态")
    total_pages: Optional[int] = Field(None, description="总页数")


class DocumentResponse(DocumentBase):
    """文档响应模式"""

    id: UUID = Field(..., description="文档ID")
    file_size: int = Field(..., description="文件大小（字节）")
    total_pages: Optional[int] = Field(None, description="总页数")
    processing_status: str = Field(..., description="处理状态")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")

    class Config:
        from_attributes = True


class TextChunkBase(BaseModel):
    """文本块基础模式"""

    content: str = Field(..., description="文本内容")
    page_number: Optional[int] = Field(None, description="页码")
    paragraph_index: Optional[int] = Field(None, description="段落索引")
    position_x: Optional[float] = Field(None, description="X坐标位置")
    position_y: Optional[float] = Field(None, description="Y坐标位置")


class TextChunkCreate(TextChunkBase):
    """创建文本块的模式"""

    document_id: UUID = Field(..., description="文档ID")
    session_id: str = Field(..., description="会话ID")
    embedding: Optional[List[float]] = Field(None, description="向量嵌入")


class TextChunkResponse(TextChunkBase):
    """文本块响应模式"""

    id: UUID = Field(..., description="文本块ID")
    document_id: UUID = Field(..., description="文档ID")
    session_id: str = Field(..., description="会话ID")
    created_at: datetime = Field(..., description="创建时间")

    class Config:
        from_attributes = True


class ImageDataBase(BaseModel):
    """图片数据基础模式"""

    image_path: str = Field(..., description="图片路径")
    page_number: Optional[int] = Field(None, description="页码")
    position_x: Optional[float] = Field(None, description="X坐标位置")
    position_y: Optional[float] = Field(None, description="Y坐标位置")
    width: Optional[float] = Field(None, description="图片宽度")
    height: Optional[float] = Field(None, description="图片高度")
    ocr_text: Optional[str] = Field(None, description="OCR提取的文本")


class ImageDataCreate(ImageDataBase):
    """创建图片数据的模式"""

    document_id: UUID = Field(..., description="文档ID")
    session_id: str = Field(..., description="会话ID")
    ocr_embedding: Optional[List[float]] = Field(None, description="OCR文本的向量嵌入")


class ImageDataResponse(ImageDataBase):
    """图片数据响应模式"""

    id: UUID = Field(..., description="图片ID")
    document_id: UUID = Field(..., description="文档ID")
    session_id: str = Field(..., description="会话ID")
    created_at: datetime = Field(..., description="创建时间")

    class Config:
        from_attributes = True


class TableDataBase(BaseModel):
    """表格数据基础模式"""

    page_number: Optional[int] = Field(None, description="页码")
    position_x: Optional[float] = Field(None, description="X坐标位置")
    position_y: Optional[float] = Field(None, description="Y坐标位置")
    table_data: Dict[str, Any] = Field(..., description="结构化表格数据")
    table_text: Optional[str] = Field(None, description="表格的文本表示")


class TableDataCreate(TableDataBase):
    """创建表格数据的模式"""

    document_id: UUID = Field(..., description="文档ID")
    session_id: str = Field(..., description="会话ID")
    embedding: Optional[List[float]] = Field(None, description="向量嵌入")


class TableDataResponse(TableDataBase):
    """表格数据响应模式"""

    id: UUID = Field(..., description="表格ID")
    document_id: UUID = Field(..., description="文档ID")
    session_id: str = Field(..., description="会话ID")
    created_at: datetime = Field(..., description="创建时间")

    class Config:
        from_attributes = True


class FormulaDataBase(BaseModel):
    """公式数据基础模式"""

    page_number: Optional[int] = Field(None, description="页码")
    position_x: Optional[float] = Field(None, description="X坐标位置")
    position_y: Optional[float] = Field(None, description="Y坐标位置")
    latex_content: str = Field(..., description="LaTeX格式的公式内容")
    text_description: Optional[str] = Field(None, description="公式的文本描述")


class FormulaDataCreate(FormulaDataBase):
    """创建公式数据的模式"""

    document_id: UUID = Field(..., description="文档ID")
    session_id: str = Field(..., description="会话ID")
    embedding: Optional[List[float]] = Field(None, description="向量嵌入")


class FormulaDataResponse(FormulaDataBase):
    """公式数据响应模式"""

    id: UUID = Field(..., description="公式ID")
    document_id: UUID = Field(..., description="文档ID")
    session_id: str = Field(..., description="会话ID")
    created_at: datetime = Field(..., description="创建时间")

    class Config:
        from_attributes = True


class ChartDataBase(BaseModel):
    """图表数据基础模式"""

    page_number: Optional[int] = Field(None, description="页码")
    position_x: Optional[float] = Field(None, description="X坐标位置")
    position_y: Optional[float] = Field(None, description="Y坐标位置")
    image_path: Optional[str] = Field(None, description="图片路径")
    chart_type: Optional[str] = Field(None, description="图表类型")
    title: Optional[str] = Field(None, description="图表标题")
    associated_title: Optional[str] = Field(None, description="匹配到的标题文本")
    title_distance: Optional[float] = Field(None, description="标题距离图表的距离")
    x_axis_label: Optional[str] = Field(None, description="X轴标签")
    y_axis_label: Optional[str] = Field(None, description="Y轴标签")
    series: Optional[Dict[str, Any]] = Field(None, description="系列信息")
    data_points: Optional[List[Dict[str, Any]]] = Field(
        None, description="数据点数组"
    )
    summary: Optional[str] = Field(None, description="图表摘要")


class ChartDataCreate(ChartDataBase):
    """创建图表数据的模式"""

    document_id: UUID = Field(..., description="文档ID")
    session_id: str = Field(..., description="会话ID")
    embedding: Optional[List[float]] = Field(None, description="向量嵌入")


class ChartDataResponse(ChartDataBase):
    """图表数据响应模式"""

    id: UUID = Field(..., description="图表ID")
    document_id: UUID = Field(..., description="文档ID")
    session_id: str = Field(..., description="会话ID")
    created_at: datetime = Field(..., description="创建时间")

    class Config:
        from_attributes = True


class DocumentMetadata(BaseModel):
    """文档元数据模式"""

    id: UUID = Field(..., description="文档ID")
    session_id: str = Field(..., description="会话ID")
    filename: str = Field(..., description="文件名")
    file_size: int = Field(..., description="文件大小")
    file_type: str = Field(..., description="文件类型")
    total_pages: Optional[int] = Field(None, description="总页数")
    processing_status: str = Field(..., description="处理状态")
    created_at: datetime = Field(..., description="创建时间")


class SourceReference(BaseModel):
    """来源引用模式"""

    document_id: str = Field(..., description="文档ID")
    document_name: str = Field(..., description="文档名称")
    page_number: Optional[int] = Field(None, description="页码")
    content_type: str = Field(..., description="内容类型: text, image, table, formula, chart")
    content: str = Field(..., description="引用内容")
    content_preview: str = Field(..., description="内容预览（截断版本）")
    position: Dict[str, float] = Field(..., description="位置信息")
    similarity_score: Optional[float] = Field(None, description="相似度分数")
    chunk_id: Optional[str] = Field(None, description="内容块ID")

    # 额外的位置和上下文信息
    paragraph_index: Optional[int] = Field(None, description="段落索引")
    section_title: Optional[str] = Field(None, description="章节标题")
    surrounding_context: Optional[str] = Field(None, description="周围上下文")

    # 特定内容类型的额外信息
    image_path: Optional[str] = Field(None, description="图片路径（仅图片和图表类型）")
    table_data: Optional[Dict[str, Any]] = Field(
        None, description="表格数据（仅表格类型）"
    )
    latex_content: Optional[str] = Field(None, description="LaTeX内容（仅公式类型）")
    
    # 图表特有信息（仅图表类型）
    chart_type: Optional[str] = Field(None, description="图表类型（仅图表类型）")
    chart_title: Optional[str] = Field(None, description="图表标题（仅图表类型）")
    x_axis_label: Optional[str] = Field(None, description="X轴标签（仅图表类型）")
    y_axis_label: Optional[str] = Field(None, description="Y轴标签（仅图表类型）")
    series: Optional[Dict[str, Any]] = Field(None, description="系列数据（仅图表类型）")
    data_points: Optional[List[Dict[str, Any]]] = Field(None, description="数据点（仅图表类型）")


class CitationInfo(BaseModel):
    """引用信息模式"""

    citation_id: str = Field(..., description="引用ID")
    document_name: str = Field(..., description="文档名称")
    page_number: Optional[int] = Field(None, description="页码")
    content_type: str = Field(..., description="内容类型")
    quoted_text: str = Field(..., description="引用的具体文本")
    context_before: Optional[str] = Field(None, description="引用前的上下文")
    context_after: Optional[str] = Field(None, description="引用后的上下文")


class DocumentSourceSummary(BaseModel):
    """文档来源摘要模式"""

    document_name: str = Field(..., description="文档名称")
    document_id: str = Field(..., description="文档ID")
    total_citations: int = Field(..., description="总引用次数")
    content_types_used: List[str] = Field(..., description="使用的内容类型")
    page_range: Optional[str] = Field(None, description="引用的页码范围")


class EnhancedRAGResponse(BaseModel):
    """增强的RAG响应模式"""

    answer: str = Field(..., description="生成的回答")
    answer_with_citations: str = Field(..., description="带引用标记的回答")
    sources: List[SourceReference] = Field(..., description="详细来源引用列表")
    citations: List[CitationInfo] = Field(..., description="引用信息列表")
    document_summaries: List[DocumentSourceSummary] = Field(
        ..., description="文档来源摘要"
    )
    total_sources_used: int = Field(..., description="使用的来源总数")
    confidence_score: Optional[float] = Field(None, description="回答置信度分数")


class RAGResponse(BaseModel):
    """RAG响应模式（保持向后兼容）"""

    answer: str = Field(..., description="生成的回答")
    sources: List[SourceReference] = Field(..., description="来源引用列表")


class DocumentUploadResponse(BaseModel):
    """文档上传响应模式"""

    document_id: UUID = Field(..., description="文档ID")
    filename: str = Field(..., description="文件名")
    status: str = Field(..., description="处理状态")
    message: str = Field(..., description="响应消息")


class SessionDeleteResponse(BaseModel):
    """会话删除响应模式"""

    message: str = Field(..., description="响应消息")
    deleted_documents: int = Field(..., description="删除的文档数量")
    deleted_chunks: int = Field(..., description="删除的文本块数量")
    deleted_images: int = Field(..., description="删除的图片数量")
    deleted_tables: int = Field(..., description="删除的表格数量")
    deleted_formulas: int = Field(..., description="删除的公式数量")
