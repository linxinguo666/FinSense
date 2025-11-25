"""
文件上传模型 - 专门用于前端聊天文件上传功能
"""

import uuid
from datetime import datetime

from app.db.base import Base
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func


class FileUpload(Base):
    """文件上传记录表 - 存储前端聊天中上传的文件信息"""

    __tablename__ = "file_uploads"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"), nullable=False)
    original_name = Column(String(255), nullable=False)
    file_path = Column(Text, nullable=False)
    file_size = Column(Integer, nullable=False)
    file_type = Column(String(50), nullable=False)
    uploaded_at = Column(DateTime(timezone=True), server_default=func.now())
    is_active = Column(Boolean, default=True)  # 是否在当前会话中活跃

    # 关系
    session = relationship("ChatSession", backref="uploaded_files")


class MessageFile(Base):
    """消息文件关联表 - 记录消息与文件的关联关系"""

    __tablename__ = "message_files"

    message_id = Column(Integer, ForeignKey("chat_messages.id"), primary_key=True)
    file_id = Column(
        UUID(as_uuid=True), ForeignKey("file_uploads.id"), primary_key=True
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # 关系
    message = relationship("ChatMessage", backref="attached_files")
    file_upload = relationship("FileUpload", backref="message_associations")
