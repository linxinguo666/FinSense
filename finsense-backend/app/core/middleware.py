"""
中间件模块
提供请求跟踪、错误处理和性能监控中间件
"""

import time
import uuid
from typing import Callable

from app.core.logging_config import get_logger, log_performance_metric
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = get_logger(__name__)


class RequestTrackingMiddleware(BaseHTTPMiddleware):
    """请求跟踪中间件"""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # 生成请求ID
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        # 记录请求开始
        start_time = time.time()

        # 获取客户端IP
        client_ip = request.client.host if request.client else "unknown"

        # 记录请求信息
        logger.info(
            f"请求开始: {request.method} {request.url.path}",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "query_params": str(request.query_params),
                "client_ip": client_ip,
                "user_agent": request.headers.get("user-agent", "unknown"),
            },
        )

        try:
            # 处理请求
            response = await call_next(request)

            # 计算处理时间
            process_time = time.time() - start_time

            # 记录请求完成
            logger.info(
                f"请求完成: {request.method} {request.url.path} - "
                f"状态码: {response.status_code} - 耗时: {process_time:.3f}s",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "process_time": process_time,
                    "client_ip": client_ip,
                },
            )

            # 记录性能指标
            log_performance_metric(
                logger,
                f"request_duration_{request.method.lower()}",
                process_time,
                "seconds",
                {
                    "path": request.url.path,
                    "status_code": response.status_code,
                },
                request_id,
            )

            # 添加响应头
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Process-Time"] = str(process_time)

            return response

        except Exception as e:
            # 计算处理时间
            process_time = time.time() - start_time

            # 记录请求错误
            logger.error(
                f"请求错误: {request.method} {request.url.path} - "
                f"错误: {str(e)} - 耗时: {process_time:.3f}s",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "error": str(e),
                    "error_type": type(e).__name__,
                    "process_time": process_time,
                    "client_ip": client_ip,
                },
                exc_info=True,
            )

            # 重新抛出异常，让全局异常处理器处理
            raise


class PerformanceMonitoringMiddleware(BaseHTTPMiddleware):
    """性能监控中间件"""

    def __init__(self, app, slow_request_threshold: float = 5.0):
        super().__init__(app)
        self.slow_request_threshold = slow_request_threshold

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.time()

        # 记录内存使用情况（如果可用）
        try:
            import psutil

            process = psutil.Process()
            memory_before = process.memory_info().rss / 1024 / 1024  # MB
        except ImportError:
            memory_before = None

        response = await call_next(request)

        process_time = time.time() - start_time

        # 记录内存使用情况
        try:
            if memory_before is not None:
                memory_after = process.memory_info().rss / 1024 / 1024  # MB
                memory_diff = memory_after - memory_before

                if abs(memory_diff) > 10:  # 内存变化超过10MB时记录
                    logger.info(
                        f"内存使用变化: {memory_diff:+.2f}MB "
                        f"({memory_before:.2f}MB -> {memory_after:.2f}MB)",
                        extra={
                            "request_id": getattr(request.state, "request_id", None),
                            "path": request.url.path,
                            "memory_before": memory_before,
                            "memory_after": memory_after,
                            "memory_diff": memory_diff,
                        },
                    )
        except:
            pass

        # 记录慢请求
        if process_time > self.slow_request_threshold:
            logger.warning(
                f"慢请求检测: {request.method} {request.url.path} - "
                f"耗时: {process_time:.3f}s (阈值: {self.slow_request_threshold}s)",
                extra={
                    "request_id": getattr(request.state, "request_id", None),
                    "method": request.method,
                    "path": request.url.path,
                    "process_time": process_time,
                    "threshold": self.slow_request_threshold,
                    "slow_request": True,
                },
            )

        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """安全头中间件"""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)

        # 添加安全头
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # 如果是HTTPS，添加HSTS头
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )

        return response


class RateLimitingMiddleware(BaseHTTPMiddleware):
    """简单的速率限制中间件"""

    def __init__(self, app, requests_per_minute: int = 60):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.request_counts = {}
        self.last_reset = time.time()

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # 每分钟重置计数器
        current_time = time.time()
        if current_time - self.last_reset > 60:
            self.request_counts.clear()
            self.last_reset = current_time

        # 获取客户端IP
        client_ip = request.client.host if request.client else "unknown"

        # 检查请求频率
        current_count = self.request_counts.get(client_ip, 0)
        if current_count >= self.requests_per_minute:
            logger.warning(
                f"速率限制触发: IP {client_ip} 超过限制 ({self.requests_per_minute}/分钟)",
                extra={
                    "client_ip": client_ip,
                    "current_count": current_count,
                    "limit": self.requests_per_minute,
                    "rate_limit_exceeded": True,
                },
            )

            from fastapi import HTTPException

            raise HTTPException(status_code=429, detail="请求频率过高，请稍后再试")

        # 增加计数
        self.request_counts[client_ip] = current_count + 1

        return await call_next(request)


class SessionContextMiddleware(BaseHTTPMiddleware):
    """会话上下文中间件"""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        session_id = None
        user_id = None

        # 尝试从不同位置获取会话信息
        try:
            # 对于SSE流式接口，不读取/重放请求体，避免与StreamingResponse冲突
            path = request.url.path
            if path.endswith("/api/chat/chat/stream"):
                return await call_next(request)

            # 从查询参数获取
            session_id = request.query_params.get("session_id")
            user_id = request.query_params.get("user_id")

            # 修改点：安全读取并重放请求体
            if not session_id and request.method in ("POST", "PUT", "PATCH"):
                try:
                    body_bytes = await request.body()
                    if body_bytes:
                        import json
                        data = json.loads(body_bytes)
                        session_id = data.get("session_id") or session_id
                        user_id = data.get("user_id") or user_id

                        original_receive = request._receive
                        sent = {"done": False}

                        async def receive():
                            # 第一次调用：把完整请求体重放给下游，并声明没有更多 body 了
                            if not sent["done"]:
                                sent["done"] = True
                                return {
                                    "type": "http.request",
                                    "body": body_bytes,
                                    "more_body": False,
                                }
                            # 后续调用：透传给原始 receive，确保能收到 http.disconnect 等
                            return await original_receive()

                        request._receive = receive
                except Exception:
                    pass

            # 从路径参数获取
            if not session_id:
                path_params = request.path_params
                session_id = path_params.get("session_id")
                user_id = path_params.get("user_id")

        except Exception as e:
            logger.debug(f"获取会话上下文失败: {str(e)}")

        # 将会话信息添加到请求状态
        if session_id:
            request.state.session_id = session_id
        if user_id:
            request.state.user_id = user_id

        # 记录会话上下文
        if session_id or user_id:
            logger.debug(
                f"会话上下文: session_id={session_id}, user_id={user_id}",
                extra={
                    "session_id": session_id,
                    "user_id": user_id,
                    "path": request.url.path,
                },
            )

        return await call_next(request)


class ErrorLoggingMiddleware(BaseHTTPMiddleware):
    """错误日志中间件"""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        try:
            response = await call_next(request)

            # 记录4xx和5xx响应
            if response.status_code >= 400:
                logger.warning(
                    f"HTTP错误响应: {request.method} {request.url.path} - "
                    f"状态码: {response.status_code}",
                    extra={
                        "request_id": getattr(request.state, "request_id", None),
                        "method": request.method,
                        "path": request.url.path,
                        "status_code": response.status_code,
                        "session_id": getattr(request.state, "session_id", None),
                        "user_id": getattr(request.state, "user_id", None),
                    },
                )

            return response

        except Exception as e:
            # 这里的异常会被全局异常处理器捕获
            # 我们只需要确保有足够的上下文信息
            logger.error(
                f"中间件异常: {request.method} {request.url.path} - {str(e)}",
                extra={
                    "request_id": getattr(request.state, "request_id", None),
                    "method": request.method,
                    "path": request.url.path,
                    "session_id": getattr(request.state, "session_id", None),
                    "user_id": getattr(request.state, "user_id", None),
                    "error_type": type(e).__name__,
                },
                exc_info=True,
            )
            raise


# 健康检查中间件
class HealthCheckMiddleware(BaseHTTPMiddleware):
    """健康检查中间件"""

    def __init__(self, app, health_check_path: str = "/health"):
        super().__init__(app)
        self.health_check_path = health_check_path

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # 如果是健康检查请求，直接返回
        if request.url.path == self.health_check_path:
            from fastapi.responses import JSONResponse

            return JSONResponse(
                content={
                    "status": "healthy",
                    "timestamp": time.time(),
                    "service": "finsense-backend",
                }
            )

        return await call_next(request)
