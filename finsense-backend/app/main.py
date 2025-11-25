from app.api import account, chat, document, session

# Import error handling and logging components
from app.core.error_handler import global_exception_handler, http_exception_handler
from app.core.logging_config import get_logger, setup_logging
from app.core.middleware import (
    ErrorLoggingMiddleware,
    HealthCheckMiddleware,
    PerformanceMonitoringMiddleware,
    RequestTrackingMiddleware,
    SecurityHeadersMiddleware,
    SessionContextMiddleware,
)

# Import all models to ensure they are registered with SQLAlchemy
from app.models import account as account_models  # noqa
from app.models import chat as chat_models  # noqa
from app.models import document as document_models  # noqa

# Initialize document processing services
from app.services import init_services  # noqa
from app.services.session_cleanup_service import start_session_cleanup
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

# 初始化日志系统
setup_logging()
logger = get_logger(__name__)

from app.core.config import settings

app = FastAPI(
    title="FinSense Backend API",
    description="金融文档分析系统后端API",
    version="1.0.0",
)

# 添加中间件（注意顺序很重要）
app.add_middleware(HealthCheckMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(ErrorLoggingMiddleware)
app.add_middleware(SessionContextMiddleware)
app.add_middleware(PerformanceMonitoringMiddleware, slow_request_threshold=5.0)
app.add_middleware(RequestTrackingMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # ⚠️ 生产环境请写具体域名，如 ["http://localhost:3000"]
    allow_credentials=True,
    allow_methods=["*"],  # 允许所有方法，包括 OPTIONS
    allow_headers=["*"],  # 允许所有请求头
)

# 添加全局异常处理器
app.add_exception_handler(Exception, global_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)


# 启动会话清理服务
@app.on_event("startup")
async def startup_event():
    """应用启动时的初始化"""
    logger.info("应用启动中...")

    try:
        await start_session_cleanup()
        logger.info("会话清理服务启动成功")
    except Exception as e:
        # 清理服务启动失败不应该阻止应用启动
        logger.warning(f"会话清理服务启动失败: {e}")

    logger.info("应用启动完成")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时的清理"""
    logger.info("应用关闭中...")

    try:
        from app.services.session_cleanup_service import stop_session_cleanup

        await stop_session_cleanup()
        logger.info("会话清理服务停止成功")
    except Exception as e:
        logger.warning(f"会话清理服务停止失败: {e}")

    logger.info("应用关闭完成")


# 健康检查端点
@app.get("/health")
async def health_check():
    """健康检查端点"""
    return {"status": "healthy", "service": "finsense-backend", "version": "1.0.0"}


# 包含API路由
app.include_router(account.router)
app.include_router(chat.router)
app.include_router(document.router)
app.include_router(session.router)
