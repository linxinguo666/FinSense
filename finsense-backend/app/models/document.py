import uuid

from app.db.base import Base
from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func


class Document(Base):
    """文档表 - 存储上传文档的基本信息"""

    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(String(255), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(Text, nullable=False)
    file_size = Column(BigInteger, nullable=False)
    file_type = Column(String(50), nullable=False)
    total_pages = Column(Integer)
    processing_status = Column(String(50), default="processing")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # 关系
    chunks = relationship(
        "DocumentChunk", back_populates="document", cascade="all, delete-orphan"
    )
    images = relationship(
        "DocumentImage", back_populates="document", cascade="all, delete-orphan"
    )
    tables = relationship(
        "DocumentTable", back_populates="document", cascade="all, delete-orphan"
    )
    formulas = relationship(
        "DocumentFormula", back_populates="document", cascade="all, delete-orphan"
    )
    charts = relationship(
        "DocumentChart", back_populates="document", cascade="all, delete-orphan"
    )


class DocumentChunk(Base):
    """文档块表 - 存储文档的文本块和向量嵌入"""

    __tablename__ = "document_chunks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id = Column(String(255), nullable=False, index=True)
    content = Column(Text, nullable=False)
    page_number = Column(Integer)
    paragraph_index = Column(Integer)
    position_x = Column(Float)
    position_y = Column(Float)
    embedding = Column(Vector(768))  # BGE local embedding 维度
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # 关系
    document = relationship("Document", back_populates="chunks")


class DocumentImage(Base):
    """文档图片表 - 存储文档中的图片信息和OCR结果"""

    __tablename__ = "document_images"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id = Column(String(255), nullable=False, index=True)
    image_path = Column(Text, nullable=False)
    page_number = Column(Integer)
    position_x = Column(Float)
    position_y = Column(Float)
    width = Column(Float)
    height = Column(Float)
    ocr_text = Column(Text)
    ocr_embedding = Column(Vector(768))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # 关系
    document = relationship("Document", back_populates="images")


class DocumentTable(Base):
    """文档表格表 - 存储文档中的表格数据"""

    __tablename__ = "document_tables"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id = Column(String(255), nullable=False, index=True)
    page_number = Column(Integer)
    position_x = Column(Float)
    position_y = Column(Float)
    table_data = Column(JSONB, nullable=False)  # 结构化表格数据
    table_text = Column(Text)  # 表格的文本表示
    associated_title = Column(Text)  # 关联的标题文本
    title_distance = Column(Float)  # 标题与表格的距离
    embedding = Column(Vector(768))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # 关系
    document = relationship("Document", back_populates="tables")


class DocumentFormula(Base):
    """文档公式表 - 存储文档中的数学公式"""

    __tablename__ = "document_formulas"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    session_id = Column(String(255), nullable=False, index=True)
    page_number = Column(Integer)
    position_x = Column(Float)
    position_y = Column(Float)
    latex_content = Column(Text, nullable=False)
    text_description = Column(Text)
    embedding = Column(Vector(768))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # 关系
    document = relationship("Document", back_populates="formulas")


class DocumentChart(Base):
    """文档图表表 - 存储文档中的图表结构化结果"""

    __tablename__ = "document_charts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    session_id = Column(String(255), nullable=False, index=True)
    page_number = Column(Integer)
    position_x = Column(Float)
    position_y = Column(Float)
    image_path = Column(Text)
    chart_type = Column(String(50))
    title = Column(Text)
    associated_title = Column(Text)
    title_distance = Column(Float)
    x_axis_label = Column(Text)
    y_axis_label = Column(Text)
    series = Column(JSONB)
    data_points = Column(JSONB)
    summary = Column(Text)
    embedding = Column(Vector(768))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # 关系
    document = relationship("Document", back_populates="charts")
