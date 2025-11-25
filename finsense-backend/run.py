import uvicorn

import os
os.environ.setdefault("WATCHFILES_FORCE_POLLING", "1")

if __name__ == "__main__":
    from app.core.config import settings
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        timeout_keep_alive=settings.request_timeout,  # Keep-alive 超时
        timeout_graceful_shutdown=30,  # 优雅关闭超时
        limit_max_requests=None,  # 不限制最大请求数
        limit_concurrency=None,  # 不限制并发数
    )
