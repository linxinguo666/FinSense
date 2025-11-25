from app.db.base import Base
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("account.id"), nullable=False)
    title = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=func.now())
    updated_at = Column(DateTime, nullable=False, default=func.now())
    messages = relationship(
        "ChatMessage",
        back_populates="session",
        order_by="ChatMessage.created_at",
        cascade="all, delete-orphan",
    )
    session_mode = relationship(
        "SessionMode",
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan",
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"), nullable=False)
    role = Column(String(16), nullable=False)
    content = Column(String, nullable=False)
    meta = Column(JSONB)
    created_at = Column(DateTime, nullable=False, default=func.now())
    session = relationship("ChatSession", back_populates="messages")


class SessionMode(Base):
    __tablename__ = "session_modes"

    session_id = Column(Integer, ForeignKey("chat_sessions.id"), primary_key=True)
    has_ever_uploaded_files = Column(Boolean, default=False, nullable=False)
    current_mode = Column(
        String(16), default="normal", nullable=False
    )  # "normal" or "rag"
    created_at = Column(DateTime, nullable=False, default=func.now())
    updated_at = Column(DateTime, nullable=False, default=func.now())
    session = relationship("ChatSession", back_populates="session_mode")
