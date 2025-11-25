"""
统一错误处理模块
提供全局异常处理和错误响应格式化功能
"""

import traceback
from typing import Any, Dict, Optional, Union

from app.core.exceptions import (
    BaseAppException,
    ConfigurationError,
    ContextRetrievalError,
    DatabaseError,
    DataIntegrityError,
    DocumentNotFoundError,
    DocumentParsingError,
    DocumentProcessingError,
    EmbeddingGenerationError,
    ExternalAPIError,
    FileSizeExceededError,
    InvalidDocumentIdError,
    InvalidSessionIdError,
    OpenAIAPIError,
    PermissionError,
    RAGError,
    ResponseGenerationError,
    ServiceError,
    ServiceUnavailableError,
    SessionAccessDeniedError,
    SessionNotFoundError,
    UnsupportedFileTypeError,
    ValidationError,
    VectorizationError,
    VectorSearchError,
    VectorStoreError,
)
from app.core.logging_config import get_logger, log_exception
from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = get_logger(__name__)


class ErrorResponse:
    """标准化错误响应格式"""

    def __init__(
        self,
        error_code: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
        status_code: int = 500,
        request_id: Optional[str] = None,
    ):
        self.error_code = error_code
        self.message = message
        self.details = details or {}
        self.status_code = status_code
        self.request_id = request_id

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        response = {
            "error": {
                "code": self.error_code,
                "message": self.message,
                "details": self.details,
            },
            "success": False,
        }

        if self.request_id:
            response["request_id"] = self.request_id

        return response

    def to_json_response(self) -> JSONResponse:
        """转换为JSON响应"""
        return JSONResponse(
            status_code=self.status_code,
            content=self.to_dict(),
        )


class ErrorHandler:
    """错误处理器"""

    def __init__(self):
        self.logger = get_logger(self.__class__.__name__)

    def handle_exception(
        self,
        exception: Exception,
        request: Optional[Request] = None,
        session_id: Optional[str] = None,
    ) -> ErrorResponse:
        """处理异常并返回标准化错误响应"""
        request_id = self._get_request_id(request)

        # 记录异常
        context = {}
        if request:
            context.update(
                {
                    "method": request.method,
                    "url": str(request.url),
                    "headers": dict(request.headers),
                }
            )

        log_exception(self.logger, exception, context, session_id)

        # 根据异常类型返回相应的错误响应
        if isinstance(exception, BaseAppException):
            return self._handle_app_exception(exception, request_id)
        elif isinstance(exception, HTTPException):
            return self._handle_http_exception(exception, request_id)
        elif isinstance(exception, SQLAlchemyError):
            return self._handle_database_exception(exception, request_id)
        elif isinstance(exception, ValueError):
            return self._handle_validation_exception(exception, request_id)
        elif isinstance(exception, FileNotFoundError):
            return self._handle_file_not_found_exception(exception, request_id)
        elif isinstance(exception, PermissionError):
            return self._handle_permission_exception(exception, request_id)
        else:
            return self._handle_unknown_exception(exception, request_id)

    def _handle_app_exception(
        self, exception: BaseAppException, request_id: Optional[str]
    ) -> ErrorResponse:
        """处理应用自定义异常"""
        status_code = self._get_status_code_for_app_exception(exception)

        return ErrorResponse(
            error_code=exception.error_code,
            message=exception.message,
            details=exception.details,
            status_code=status_code,
            request_id=request_id,
        )

    def _handle_http_exception(
        self, exception: HTTPException, request_id: Optional[str]
    ) -> ErrorResponse:
        """处理HTTP异常"""
        return ErrorResponse(
            error_code="HTTP_ERROR",
            message=exception.detail,
            status_code=exception.status_code,
            request_id=request_id,
        )

    def _handle_database_exception(
        self, exception: SQLAlchemyError, request_id: Optional[str]
    ) -> ErrorResponse:
        """处理数据库异常"""
        if isinstance(exception, IntegrityError):
            return ErrorResponse(
                error_code="DATA_INTEGRITY_ERROR",
                message="数据完整性错误",
                details={"database_error": str(exception.orig)},
                status_code=status.HTTP_400_BAD_REQUEST,
                request_id=request_id,
            )
        elif isinstance(exception, OperationalError):
            return ErrorResponse(
                error_code="DATABASE_OPERATIONAL_ERROR",
                message="数据库操作错误",
                details={"database_error": str(exception.orig)},
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                request_id=request_id,
            )
        else:
            return ErrorResponse(
                error_code="DATABASE_ERROR",
                message="数据库错误",
                details={"database_error": str(exception)},
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                request_id=request_id,
            )

    def _handle_validation_exception(
        self, exception: ValueError, request_id: Optional[str]
    ) -> ErrorResponse:
        """处理验证异常"""
        return ErrorResponse(
            error_code="VALIDATION_ERROR",
            message=str(exception),
            status_code=status.HTTP_400_BAD_REQUEST,
            request_id=request_id,
        )

    def _handle_file_not_found_exception(
        self, exception: FileNotFoundError, request_id: Optional[str]
    ) -> ErrorResponse:
        """处理文件未找到异常"""
        return ErrorResponse(
            error_code="FILE_NOT_FOUND",
            message="文件不存在",
            details={"filename": str(exception)},
            status_code=status.HTTP_404_NOT_FOUND,
            request_id=request_id,
        )

    def _handle_permission_exception(
        self, exception: PermissionError, request_id: Optional[str]
    ) -> ErrorResponse:
        """处理权限异常"""
        return ErrorResponse(
            error_code="PERMISSION_DENIED",
            message="权限不足",
            details={"permission_error": str(exception)},
            status_code=status.HTTP_403_FORBIDDEN,
            request_id=request_id,
        )

    def _handle_unknown_exception(
        self, exception: Exception, request_id: Optional[str]
    ) -> ErrorResponse:
        """处理未知异常"""
        return ErrorResponse(
            error_code="INTERNAL_SERVER_ERROR",
            message="内部服务器错误",
            details={
                "exception_type": type(exception).__name__,
                "exception_message": str(exception),
            },
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            request_id=request_id,
        )

    def _get_status_code_for_app_exception(self, exception: BaseAppException) -> int:
        """根据应用异常类型获取HTTP状态码"""
        status_code_mapping = {
            # 文档处理相关
            UnsupportedFileTypeError: status.HTTP_400_BAD_REQUEST,
            FileSizeExceededError: status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            DocumentParsingError: status.HTTP_422_UNPROCESSABLE_ENTITY,
            VectorizationError: status.HTTP_500_INTERNAL_SERVER_ERROR,
            # 数据库相关
            SessionNotFoundError: status.HTTP_404_NOT_FOUND,
            DocumentNotFoundError: status.HTTP_404_NOT_FOUND,
            DataIntegrityError: status.HTTP_400_BAD_REQUEST,
            # 向量存储相关
            VectorSearchError: status.HTTP_500_INTERNAL_SERVER_ERROR,
            EmbeddingGenerationError: status.HTTP_500_INTERNAL_SERVER_ERROR,
            # RAG相关
            ContextRetrievalError: status.HTTP_500_INTERNAL_SERVER_ERROR,
            ResponseGenerationError: status.HTTP_500_INTERNAL_SERVER_ERROR,
            # 服务相关
            ServiceUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
            ConfigurationError: status.HTTP_500_INTERNAL_SERVER_ERROR,
            # 权限相关
            SessionAccessDeniedError: status.HTTP_403_FORBIDDEN,
            # 外部API相关
            OpenAIAPIError: status.HTTP_502_BAD_GATEWAY,
            # 验证相关
            InvalidSessionIdError: status.HTTP_400_BAD_REQUEST,
            InvalidDocumentIdError: status.HTTP_400_BAD_REQUEST,
        }

        return status_code_mapping.get(
            type(exception), status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    def _get_request_id(self, request: Optional[Request]) -> Optional[str]:
        """获取请求ID"""
        if request and hasattr(request.state, "request_id"):
            return request.state.request_id
        return None


# 全局错误处理器实例
error_handler = ErrorHandler()


# FastAPI异常处理器
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """全局异常处理器"""
    session_id = None

    # 尝试从请求中获取session_id
    try:
        if request.method == "POST":
            body = await request.body()
            if body:
                import json

                try:
                    data = json.loads(body)
                    session_id = data.get("session_id")
                except:
                    pass
        elif request.method == "GET":
            session_id = request.query_params.get("session_id")
    except:
        pass

    error_response = error_handler.handle_exception(exc, request, session_id)
    return error_response.to_json_response()


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    """HTTP异常处理器"""
    error_response = error_handler.handle_exception(exc, request)
    return error_response.to_json_response()


# 装饰器用于处理函数异常
def handle_exceptions(
    default_error_code: str = "OPERATION_ERROR",
    default_message: str = "操作失败",
    reraise: bool = False,
):
    """异常处理装饰器"""

    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                if reraise:
                    raise
                logger.error(f"函数 {func.__name__} 执行失败: {str(e)}", exc_info=True)
                if isinstance(e, BaseAppException):
                    raise
                raise BaseAppException(
                    message=f"{default_message}: {str(e)}",
                    error_code=default_error_code,
                    original_exception=e,
                )

        def sync_wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                if reraise:
                    raise
                logger.error(f"函数 {func.__name__} 执行失败: {str(e)}", exc_info=True)
                if isinstance(e, BaseAppException):
                    raise
                raise BaseAppException(
                    message=f"{default_message}: {str(e)}",
                    error_code=default_error_code,
                    original_exception=e,
                )

        # 检查是否是异步函数
        import asyncio

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


# 上下文管理器用于处理操作异常
class ErrorContext:
    """错误上下文管理器"""

    def __init__(
        self,
        operation: str,
        session_id: Optional[str] = None,
        logger: Optional[Any] = None,
        reraise: bool = True,
    ):
        self.operation = operation
        self.session_id = session_id
        self.logger = logger or get_logger(__name__)
        self.reraise = reraise
        self.start_time = None

    def __enter__(self):
        import time

        self.start_time = time.time()
        self.logger.info(f"开始操作: {self.operation}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        import time

        duration = time.time() - self.start_time if self.start_time else 0

        if exc_type is None:
            self.logger.info(f"操作成功: {self.operation} (耗时: {duration:.2f}s)")
        else:
            self.logger.error(
                f"操作失败: {self.operation} (耗时: {duration:.2f}s) - {str(exc_val)}",
                exc_info=True,
            )

            if self.reraise:
                # 如果是应用异常，直接重新抛出
                if isinstance(exc_val, BaseAppException):
                    return False

                # 否则包装为应用异常
                raise BaseAppException(
                    message=f"操作失败: {self.operation} - {str(exc_val)}",
                    error_code="OPERATION_ERROR",
                    details={"operation": self.operation, "duration": duration},
                    original_exception=exc_val,
                )

        return not self.reraise


# 回滚机制
class TransactionRollback:
    """事务回滚管理器"""

    def __init__(self, db_session, logger: Optional[Any] = None):
        self.db_session = db_session
        self.logger = logger or get_logger(__name__)
        self.rollback_actions = []

    def add_rollback_action(self, action, *args, **kwargs):
        """添加回滚动作"""
        self.rollback_actions.append((action, args, kwargs))

    async def rollback(self):
        """执行回滚"""
        self.logger.warning("开始执行事务回滚")

        # 回滚数据库事务
        try:
            await self.db_session.rollback()
            self.logger.info("数据库事务回滚成功")
        except Exception as e:
            self.logger.error(f"数据库事务回滚失败: {str(e)}")

        # 执行自定义回滚动作
        for action, args, kwargs in reversed(self.rollback_actions):
            try:
                if asyncio.iscoroutinefunction(action):
                    await action(*args, **kwargs)
                else:
                    action(*args, **kwargs)
                self.logger.info(f"回滚动作执行成功: {action.__name__}")
            except Exception as e:
                self.logger.error(f"回滚动作执行失败: {action.__name__} - {str(e)}")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            # 同步版本的回滚
            import asyncio

            try:
                loop = asyncio.get_event_loop()
                loop.run_until_complete(self.rollback())
            except:
                # 如果无法获取事件循环，执行同步回滚
                try:
                    self.db_session.rollback()
                except:
                    pass

        return False


# 重试机制
def retry_on_error(
    max_retries: int = 3,
    delay: float = 1.0,
    backoff_factor: float = 2.0,
    exceptions: tuple = (Exception,),
):
    """重试装饰器"""

    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            last_exception = None
            current_delay = delay

            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        logger.warning(
                            f"函数 {func.__name__} 第 {attempt + 1} 次尝试失败，"
                            f"{current_delay}秒后重试: {str(e)}"
                        )
                        await asyncio.sleep(current_delay)
                        current_delay *= backoff_factor
                    else:
                        logger.error(
                            f"函数 {func.__name__} 重试 {max_retries} 次后仍然失败: {str(e)}"
                        )

            raise last_exception

        def sync_wrapper(*args, **kwargs):
            import time

            last_exception = None
            current_delay = delay

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        logger.warning(
                            f"函数 {func.__name__} 第 {attempt + 1} 次尝试失败，"
                            f"{current_delay}秒后重试: {str(e)}"
                        )
                        time.sleep(current_delay)
                        current_delay *= backoff_factor
                    else:
                        logger.error(
                            f"函数 {func.__name__} 重试 {max_retries} 次后仍然失败: {str(e)}"
                        )

            raise last_exception

        import asyncio

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator
