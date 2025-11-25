from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    secret_key: str
    algorithm: str = "HS256"

    # OpenAI configuration for document processing
    openai_api_key: Optional[str] = None
    openai_embedding_model: str = "text-embedding-3-small"

    # Document processing configuration
    max_file_size_mb: int = 200  # 增加到200MB
    storage_path: str = "storage"
    
    # HTTP timeout configuration (in seconds)
    request_timeout: int = 600  # 10分钟超时
    upload_timeout: int = 1200  # 上传超时20分钟
    
    # File upload optimization
    enable_streaming_upload: bool = True  # 启用流式上传
    chunk_size_kb: int = 8192  # 8MB chunk size for streaming
    
    # Local embedding configuration (BGE models)
    embedding_model: str = "BAAI/bge-base-zh-v1.5"  # 推荐：平衡性能和效率
    # 可选模型:
    # - "BAAI/bge-large-zh-v1.5": 1024维，效果最好但较慢
    # - "BAAI/bge-small-zh-v1.5": 512维，速度最快
    embedding_device: str = "cpu"  # 'cuda' for GPU, 'cpu' for CPU
    embedding_use_fp16: bool = True  # 半精度加速
    embedding_batch_size: int = 128  # 批量处理大小
    embedding_normalize: bool = True  # 归一化向量

    # Logging configuration
    log_level: str = "INFO"
    log_file_max_size_mb: int = 10
    log_file_backup_count: int = 5
    enable_debug_logging: bool = False

    # Error handling configuration
    enable_detailed_errors: bool = True
    max_error_details_length: int = 1000

    # Performance monitoring
    slow_request_threshold_seconds: float = 5.0
    enable_performance_monitoring: bool = True

    # Rate limiting
    rate_limit_requests_per_minute: int = 60
    enable_rate_limiting: bool = False

    class Config:
        env_file = ".env"


settings = Settings()
