from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class ChatRequest(BaseModel):
    user_id: int
    message: str
    session_id: Optional[int] = None


class ChatResponse(BaseModel):
    response: str
    session_id: int
    title: Optional[str] = None

    class Config:
        from_attributes = True


class RAGChatRequest(BaseModel):
    """RAG聊天请求模型"""

    user_id: int
    message: str
    session_id: Optional[int] = None
    use_documents: bool = True  # 是否使用文档检索


class RAGChatResponse(BaseModel):
    """RAG聊天响应模型"""

    response: str
    session_id: int
    title: Optional[str] = None
    has_document_context: bool = False  # 是否使用了文档上下文
    document_sources: Optional[List[dict]] = None  # 文档来源信息

    class Config:
        from_attributes = True


class ChatMessageOut(BaseModel):
    """聊天消息输出模型"""

    id: int
    role: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


class ChatSessionSimple(BaseModel):
    """简化的会话信息，不包含消息内容"""

    id: int
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ChatSessionDetail(BaseModel):
    """详细的会话信息，包含消息内容"""

    id: int
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    messages: List[ChatMessageOut] = []

    class Config:
        from_attributes = True


class UserSessionsResponse(BaseModel):
    """用户会话列表响应"""

    sessions: List[ChatSessionSimple]
    total: int


class SessionModeRequest(BaseModel):
    """会话模式更新请求"""

    has_ever_uploaded_files: Optional[bool] = None
    current_mode: Optional[str] = None  # "normal" or "rag"


class SessionModeResponse(BaseModel):
    """会话模式响应"""

    session_id: int
    has_ever_uploaded_files: bool
    current_mode: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
