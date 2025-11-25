"""
日志配置模块
提供统一的日志配置和管理功能
"""

import logging
import logging.config
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from app.core.config import settings


class ContextFilter(logging.Filter):
    """上下文过滤器，添加额外的上下文信息"""

    def filter(self, record: logging.LogRecord) -> bool:
        # 添加时间戳
        record.timestamp = datetime.utcnow().isoformat()

        # 添加进程和线程信息
        record.process_name = "finsense-backend"

        # 如果有异常信息，添加异常类型
        if record.exc_info:
            record.exception_type = record.exc_info[0].__name__

        return True


class SessionContextFilter(logging.Filter):
    """会话上下文过滤器，添加会话相关信息"""

    def __init__(self, session_id: Optional[str] = None, user_id: Optional[str] = None):
        super().__init__()
        self.session_id = session_id
        self.user_id = user_id

    def filter(self, record: logging.LogRecord) -> bool:
        if self.session_id:
            record.session_id = self.session_id
        if self.user_id:
            record.user_id = self.user_id
        return True


def create_log_directory() -> Path:
    """创建日志目录"""
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    return log_dir


def get_logging_config() -> Dict[str, Any]:
    """获取日志配置"""
    log_dir = create_log_directory()

    # 根据环境确定日志级别
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    debug_mode = os.getenv("DEBUG", "false").lower() == "true"

    if debug_mode:
        log_level = "DEBUG"

    config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "detailed": {
                "format": (
                    "%(asctime)s | %(levelname)-8s | %(name)-20s | "
                    "%(funcName)-15s:%(lineno)-4d | %(message)s"
                ),
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
            "simple": {
                "format": "%(asctime)s | %(levelname)-8s | %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
            "json": {
                "format": (
                    '{"timestamp": "%(timestamp)s", "level": "%(levelname)s", '
                    '"logger": "%(name)s", "function": "%(funcName)s", '
                    '"line": %(lineno)d, "message": "%(message)s"'
                    "%(session_info)s%(exception_info)s}"
                ),
            },
        },
        "filters": {
            "context_filter": {
                "()": ContextFilter,
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "level": log_level,
                "formatter": "detailed" if debug_mode else "simple",
                "stream": sys.stdout,
                "filters": ["context_filter"],
            },
            "file_all": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "DEBUG",
                "formatter": "detailed",
                "filename": str(log_dir / "app.log"),
                "maxBytes": 10485760,  # 10MB
                "backupCount": 5,
                "encoding": "utf8",
                "filters": ["context_filter"],
            },
            "file_error": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "ERROR",
                "formatter": "detailed",
                "filename": str(log_dir / "error.log"),
                "maxBytes": 10485760,  # 10MB
                "backupCount": 10,
                "encoding": "utf8",
                "filters": ["context_filter"],
            },
            "file_document": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "INFO",
                "formatter": "detailed",
                "filename": str(log_dir / "document_processing.log"),
                "maxBytes": 10485760,  # 10MB
                "backupCount": 5,
                "encoding": "utf8",
                "filters": ["context_filter"],
            },
            "file_rag": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "INFO",
                "formatter": "detailed",
                "filename": str(log_dir / "rag.log"),
                "maxBytes": 10485760,  # 10MB
                "backupCount": 5,
                "encoding": "utf8",
                "filters": ["context_filter"],
            },
            "file_database": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "INFO",
                "formatter": "detailed",
                "filename": str(log_dir / "database.log"),
                "maxBytes": 10485760,  # 10MB
                "backupCount": 5,
                "encoding": "utf8",
                "filters": ["context_filter"],
            },
        },
        "loggers": {
            # 根日志器
            "": {
                "level": log_level,
                "handlers": ["console", "file_all", "file_error"],
                "propagate": False,
            },
            # 应用日志器
            "app": {
                "level": log_level,
                "handlers": ["console", "file_all", "file_error"],
                "propagate": False,
            },
            # 文档处理日志器
            "app.services.document_processor": {
                "level": "INFO",
                "handlers": ["console", "file_document", "file_error"],
                "propagate": False,
            },
            "app.services.chunking_service": {
                "level": "INFO",
                "handlers": ["console", "file_document", "file_error"],
                "propagate": False,
            },
            "app.services.document_vectorization_service": {
                "level": "INFO",
                "handlers": ["console", "file_document", "file_error"],
                "propagate": False,
            },
            # RAG相关日志器
            "app.services.rag_service": {
                "level": "INFO",
                "handlers": ["console", "file_rag", "file_error"],
                "propagate": False,
            },
            "app.services.vector_storage_service": {
                "level": "INFO",
                "handlers": ["console", "file_rag", "file_error"],
                "propagate": False,
            },
            "app.services.citation_service": {
                "level": "INFO",
                "handlers": ["console", "file_rag", "file_error"],
                "propagate": False,
            },
            # 数据库日志器
            "app.crud": {
                "level": "INFO",
                "handlers": ["console", "file_database", "file_error"],
                "propagate": False,
            },
            "app.db": {
                "level": "INFO",
                "handlers": ["console", "file_database", "file_error"],
                "propagate": False,
            },
            # API日志器
            "app.api": {
                "level": "INFO",
                "handlers": ["console", "file_all", "file_error"],
                "propagate": False,
            },
            # 第三方库日志器
            "sqlalchemy.engine": {
                "level": "WARNING",
                "handlers": ["file_database"],
                "propagate": False,
            },
            "uvicorn": {
                "level": "INFO",
                "handlers": ["console"],
                "propagate": False,
            },
            "fastapi": {
                "level": "INFO",
                "handlers": ["console", "file_all"],
                "propagate": False,
            },
        },
    }

    return config


def setup_logging() -> None:
    """设置日志配置"""
    config = get_logging_config()
    logging.config.dictConfig(config)

    # 设置根日志器
    root_logger = logging.getLogger()
    root_logger.info("日志系统初始化完成")


def get_logger(name: str) -> logging.Logger:
    """获取指定名称的日志器"""
    return logging.getLogger(name)


def get_session_logger(
    name: str, session_id: Optional[str] = None, user_id: Optional[str] = None
) -> logging.Logger:
    """获取带会话上下文的日志器"""
    logger = logging.getLogger(name)

    # 添加会话上下文过滤器
    if session_id or user_id:
        session_filter = SessionContextFilter(session_id, user_id)
        logger.addFilter(session_filter)

    return logger


class LoggerMixin:
    """日志器混入类，为类提供日志功能"""

    @property
    def logger(self) -> logging.Logger:
        """获取类的日志器"""
        return logging.getLogger(
            f"{self.__class__.__module__}.{self.__class__.__name__}"
        )

    def get_session_logger(
        self, session_id: Optional[str] = None, user_id: Optional[str] = None
    ) -> logging.Logger:
        """获取带会话上下文的日志器"""
        return get_session_logger(
            f"{self.__class__.__module__}.{self.__class__.__name__}",
            session_id,
            user_id,
        )


class StructuredLogger:
    """结构化日志器，提供更丰富的日志记录功能"""

    def __init__(self, name: str):
        self.logger = logging.getLogger(name)

    def log_operation_start(
        self,
        operation: str,
        details: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
    ) -> None:
        """记录操作开始"""
        message = f"开始操作: {operation}"
        extra = {"operation": operation, "stage": "start"}
        if details:
            extra.update(details)
        if session_id:
            extra["session_id"] = session_id

        self.logger.info(message, extra=extra)

    def log_operation_success(
        self,
        operation: str,
        duration: Optional[float] = None,
        details: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
    ) -> None:
        """记录操作成功"""
        message = f"操作成功: {operation}"
        if duration:
            message += f" (耗时: {duration:.2f}s)"

        extra = {"operation": operation, "stage": "success"}
        if duration:
            extra["duration"] = duration
        if details:
            extra.update(details)
        if session_id:
            extra["session_id"] = session_id

        self.logger.info(message, extra=extra)

    def log_operation_error(
        self,
        operation: str,
        error: Exception,
        duration: Optional[float] = None,
        details: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
    ) -> None:
        """记录操作错误"""
        message = f"操作失败: {operation} - {str(error)}"
        if duration:
            message += f" (耗时: {duration:.2f}s)"

        extra = {
            "operation": operation,
            "stage": "error",
            "error_type": type(error).__name__,
            "error_message": str(error),
        }
        if duration:
            extra["duration"] = duration
        if details:
            extra.update(details)
        if session_id:
            extra["session_id"] = session_id

        self.logger.error(message, extra=extra, exc_info=True)

    def log_document_processing(
        self,
        document_id: str,
        filename: str,
        stage: str,
        status: str,
        details: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
    ) -> None:
        """记录文档处理日志"""
        message = f"文档处理 [{stage}]: {filename} ({document_id}) - {status}"

        extra = {
            "document_id": document_id,
            "filename": filename,
            "processing_stage": stage,
            "status": status,
        }
        if details:
            extra.update(details)
        if session_id:
            extra["session_id"] = session_id

        if status.lower() in ["error", "failed", "failure"]:
            self.logger.error(message, extra=extra)
        elif status.lower() in ["warning", "warn"]:
            self.logger.warning(message, extra=extra)
        else:
            self.logger.info(message, extra=extra)

    def log_rag_query(
        self,
        query: str,
        session_id: str,
        results_count: int,
        duration: Optional[float] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """记录RAG查询日志"""
        message = f"RAG查询: {query[:50]}... (结果数: {results_count})"
        if duration:
            message += f" (耗时: {duration:.2f}s)"

        extra = {
            "query": query,
            "session_id": session_id,
            "results_count": results_count,
            "operation": "rag_query",
        }
        if duration:
            extra["duration"] = duration
        if details:
            extra.update(details)

        self.logger.info(message, extra=extra)

    def log_database_operation(
        self,
        operation: str,
        table: str,
        record_id: Optional[str] = None,
        affected_rows: Optional[int] = None,
        duration: Optional[float] = None,
        session_id: Optional[str] = None,
    ) -> None:
        """记录数据库操作日志"""
        message = f"数据库操作: {operation} - {table}"
        if record_id:
            message += f" (ID: {record_id})"
        if affected_rows is not None:
            message += f" (影响行数: {affected_rows})"
        if duration:
            message += f" (耗时: {duration:.2f}s)"

        extra = {
            "operation": operation,
            "table": table,
            "database_operation": True,
        }
        if record_id:
            extra["record_id"] = record_id
        if affected_rows is not None:
            extra["affected_rows"] = affected_rows
        if duration:
            extra["duration"] = duration
        if session_id:
            extra["session_id"] = session_id

        self.logger.info(message, extra=extra)


# 全局结构化日志器实例
app_logger = StructuredLogger("app")
document_logger = StructuredLogger("app.services.document_processor")
rag_logger = StructuredLogger("app.services.rag_service")
database_logger = StructuredLogger("app.db")


def log_exception(
    logger: logging.Logger,
    exception: Exception,
    context: Optional[Dict[str, Any]] = None,
    session_id: Optional[str] = None,
) -> None:
    """记录异常信息"""
    message = f"异常发生: {type(exception).__name__} - {str(exception)}"

    extra = {
        "exception_type": type(exception).__name__,
        "exception_message": str(exception),
    }
    if context:
        extra.update(context)
    if session_id:
        extra["session_id"] = session_id

    logger.error(message, extra=extra, exc_info=True)


def log_performance_metric(
    logger: logging.Logger,
    metric_name: str,
    value: float,
    unit: str = "seconds",
    context: Optional[Dict[str, Any]] = None,
    session_id: Optional[str] = None,
) -> None:
    """记录性能指标"""
    message = f"性能指标: {metric_name} = {value} {unit}"

    extra = {
        "metric_name": metric_name,
        "metric_value": value,
        "metric_unit": unit,
        "performance_metric": True,
    }
    if context:
        extra.update(context)
    if session_id:
        extra["session_id"] = session_id

    logger.info(message, extra=extra)


# 初始化日志系统
if __name__ != "__main__":
    setup_logging()
