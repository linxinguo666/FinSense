"""
统一异常定义模块
定义系统中使用的各种异常类型
"""

from typing import Any, Dict, Optional


class BaseAppException(Exception):
    """应用基础异常类"""

    def __init__(
        self,
        message: str,
        error_code: str = "UNKNOWN_ERROR",
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        self.message = message
        self.error_code = error_code
        self.details = details or {}
        self.original_exception = original_exception
        super().__init__(self.message)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "error_code": self.error_code,
            "message": self.message,
            "details": self.details,
        }


# 文档处理相关异常
class DocumentProcessingError(BaseAppException):
    """文档处理异常基类"""

    def __init__(
        self,
        message: str,
        error_code: str = "DOCUMENT_PROCESSING_ERROR",
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        super().__init__(message, error_code, details, original_exception)


class UnsupportedFileTypeError(DocumentProcessingError):
    """不支持的文件类型异常"""

    def __init__(
        self,
        file_type: str,
        supported_types: Optional[list] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        message = f"不支持的文件类型: {file_type}"
        if supported_types:
            message += f"。支持的类型: {', '.join(supported_types)}"

        error_details = {"file_type": file_type}
        if supported_types:
            error_details["supported_types"] = supported_types
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="UNSUPPORTED_FILE_TYPE",
            details=error_details,
        )


class FileSizeExceededError(DocumentProcessingError):
    """文件大小超限异常"""

    def __init__(
        self,
        file_size: int,
        max_size: int,
        filename: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        message = f"文件大小超过限制。当前大小: {file_size // (1024*1024)}MB，最大允许: {max_size // (1024*1024)}MB"
        if filename:
            message = f"文件 '{filename}' " + message

        error_details = {
            "file_size": file_size,
            "max_size": max_size,
            "file_size_mb": file_size // (1024 * 1024),
            "max_size_mb": max_size // (1024 * 1024),
        }
        if filename:
            error_details["filename"] = filename
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="FILE_SIZE_EXCEEDED",
            details=error_details,
        )


class DocumentParsingError(DocumentProcessingError):
    """文档解析异常"""

    def __init__(
        self,
        filename: str,
        parsing_stage: str,
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        message = f"文档解析失败: {filename} (阶段: {parsing_stage})"

        error_details = {"filename": filename, "parsing_stage": parsing_stage}
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="DOCUMENT_PARSING_ERROR",
            details=error_details,
            original_exception=original_exception,
        )


class VectorizationError(DocumentProcessingError):
    """向量化处理异常"""

    def __init__(
        self,
        content_type: str,
        content_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        message = f"向量化处理失败: {content_type}"
        if content_id:
            message += f" (ID: {content_id})"

        error_details = {"content_type": content_type}
        if content_id:
            error_details["content_id"] = content_id
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="VECTORIZATION_ERROR",
            details=error_details,
            original_exception=original_exception,
        )


# 数据库相关异常
class DatabaseError(BaseAppException):
    """数据库异常基类"""

    def __init__(
        self,
        message: str,
        error_code: str = "DATABASE_ERROR",
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        super().__init__(message, error_code, details, original_exception)


class SessionNotFoundError(DatabaseError):
    """会话不存在异常"""

    def __init__(
        self,
        session_id: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        message = f"会话不存在: {session_id}"
        error_details = {"session_id": session_id}
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="SESSION_NOT_FOUND",
            details=error_details,
        )


class DocumentNotFoundError(DatabaseError):
    """文档不存在异常"""

    def __init__(
        self,
        document_id: str,
        session_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        message = f"文档不存在: {document_id}"
        if session_id:
            message += f" (会话: {session_id})"

        error_details = {"document_id": document_id}
        if session_id:
            error_details["session_id"] = session_id
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="DOCUMENT_NOT_FOUND",
            details=error_details,
        )


class DataIntegrityError(DatabaseError):
    """数据完整性异常"""

    def __init__(
        self,
        operation: str,
        table: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        message = f"数据完整性错误: {operation}"
        if table:
            message += f" (表: {table})"

        error_details = {"operation": operation}
        if table:
            error_details["table"] = table
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="DATA_INTEGRITY_ERROR",
            details=error_details,
            original_exception=original_exception,
        )


# 向量存储相关异常
class VectorStoreError(BaseAppException):
    """向量存储异常基类"""

    def __init__(
        self,
        message: str,
        error_code: str = "VECTOR_STORE_ERROR",
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        super().__init__(message, error_code, details, original_exception)


class VectorSearchError(VectorStoreError):
    """向量搜索异常"""

    def __init__(
        self,
        query: str,
        session_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        message = f"向量搜索失败: {query[:50]}..."
        if session_id:
            message += f" (会话: {session_id})"

        error_details = {"query": query}
        if session_id:
            error_details["session_id"] = session_id
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="VECTOR_SEARCH_ERROR",
            details=error_details,
            original_exception=original_exception,
        )


class EmbeddingGenerationError(VectorStoreError):
    """嵌入向量生成异常"""

    def __init__(
        self,
        content: str,
        model: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        message = f"嵌入向量生成失败: {content[:50]}..."
        if model:
            message += f" (模型: {model})"

        error_details = {"content_preview": content[:100]}
        if model:
            error_details["model"] = model
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="EMBEDDING_GENERATION_ERROR",
            details=error_details,
            original_exception=original_exception,
        )


# RAG相关异常
class RAGError(BaseAppException):
    """RAG异常基类"""

    def __init__(
        self,
        message: str,
        error_code: str = "RAG_ERROR",
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        super().__init__(message, error_code, details, original_exception)


class ContextRetrievalError(RAGError):
    """上下文检索异常"""

    def __init__(
        self,
        query: str,
        session_id: str,
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        message = f"上下文检索失败: {query[:50]}... (会话: {session_id})"

        error_details = {"query": query, "session_id": session_id}
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="CONTEXT_RETRIEVAL_ERROR",
            details=error_details,
            original_exception=original_exception,
        )


class ResponseGenerationError(RAGError):
    """响应生成异常"""

    def __init__(
        self,
        query: str,
        model: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        message = f"响应生成失败: {query[:50]}..."
        if model:
            message += f" (模型: {model})"

        error_details = {"query": query}
        if model:
            error_details["model"] = model
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="RESPONSE_GENERATION_ERROR",
            details=error_details,
            original_exception=original_exception,
        )


# 服务相关异常
class ServiceError(BaseAppException):
    """服务异常基类"""

    def __init__(
        self,
        message: str,
        service_name: str,
        error_code: str = "SERVICE_ERROR",
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        error_details = {"service_name": service_name}
        if details:
            error_details.update(details)

        super().__init__(message, error_code, error_details, original_exception)


class ServiceUnavailableError(ServiceError):
    """服务不可用异常"""

    def __init__(
        self,
        service_name: str,
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        message = f"服务不可用: {service_name}"

        super().__init__(
            message=message,
            service_name=service_name,
            error_code="SERVICE_UNAVAILABLE",
            details=details,
            original_exception=original_exception,
        )


class ConfigurationError(ServiceError):
    """配置错误异常"""

    def __init__(
        self,
        service_name: str,
        config_key: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        message = f"配置错误: {service_name} - {config_key}"

        error_details = {"config_key": config_key}
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            service_name=service_name,
            error_code="CONFIGURATION_ERROR",
            details=error_details,
        )


# 权限相关异常
class PermissionError(BaseAppException):
    """权限异常基类"""

    def __init__(
        self,
        message: str,
        resource: str,
        action: str,
        user_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        error_details = {"resource": resource, "action": action}
        if user_id:
            error_details["user_id"] = user_id
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="PERMISSION_DENIED",
            details=error_details,
        )


class SessionAccessDeniedError(PermissionError):
    """会话访问拒绝异常"""

    def __init__(
        self,
        session_id: str,
        user_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        message = f"无权访问会话: {session_id}"
        if user_id:
            message += f" (用户: {user_id})"

        super().__init__(
            message=message,
            resource="session",
            action="access",
            user_id=user_id,
            details=details,
        )


# 外部API相关异常
class ExternalAPIError(BaseAppException):
    """外部API异常基类"""

    def __init__(
        self,
        message: str,
        api_name: str,
        status_code: Optional[int] = None,
        error_code: str = "EXTERNAL_API_ERROR",
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        error_details = {"api_name": api_name}
        if status_code:
            error_details["status_code"] = status_code
        if details:
            error_details.update(details)

        super().__init__(message, error_code, error_details, original_exception)


class OpenAIAPIError(ExternalAPIError):
    """OpenAI API异常"""

    def __init__(
        self,
        message: str,
        operation: str,
        status_code: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
        original_exception: Optional[Exception] = None,
    ):
        error_details = {"operation": operation}
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            api_name="OpenAI",
            status_code=status_code,
            error_code="OPENAI_API_ERROR",
            details=error_details,
            original_exception=original_exception,
        )


# 验证相关异常
class ValidationError(BaseAppException):
    """验证异常基类"""

    def __init__(
        self,
        message: str,
        field: str,
        value: Any = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        error_details = {"field": field}
        if value is not None:
            error_details["value"] = str(value)
        if details:
            error_details.update(details)

        super().__init__(
            message=message,
            error_code="VALIDATION_ERROR",
            details=error_details,
        )


class InvalidSessionIdError(ValidationError):
    """无效会话ID异常"""

    def __init__(
        self,
        session_id: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        message = f"无效的会话ID: {session_id}"

        super().__init__(
            message=message,
            field="session_id",
            value=session_id,
            details=details,
        )


class InvalidDocumentIdError(ValidationError):
    """无效文档ID异常"""

    def __init__(
        self,
        document_id: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        message = f"无效的文档ID: {document_id}"

        super().__init__(
            message=message,
            field="document_id",
            value=document_id,
            details=details,
        )
