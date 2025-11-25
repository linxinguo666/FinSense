"""
文档上传和管理 API 端点
"""

import logging
import os
import uuid

import aiofiles
from app.core.config import settings
from app.crud.document import document_crud
from app.db.session import get_db
from app.schemas.document import DocumentCreate, DocumentUploadResponse
from app.services.service_manager import get_document_processing_service
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

# 配置文件上传限制
MAX_FILE_SIZE = settings.max_file_size_mb * 1024 * 1024  # 从配置文件读取
ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".doc",
    ".txt",
    ".md",
    ".rtf",
    ".html",
    ".htm",
    ".xlsx",
    ".xls",
    ".pptx",
    ".ppt",
}


def validate_file_size(file: UploadFile) -> None:
    """验证文件大小"""
    if file.size and file.size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"文件大小超过限制。最大允许大小: {MAX_FILE_SIZE // (1024*1024)}MB",
        )


def validate_file_type(filename: str) -> None:
    """验证文件类型"""
    if not filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")

    file_extension = os.path.splitext(filename.lower())[1]
    if file_extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式: {file_extension}. 支持的格式: {', '.join(ALLOWED_EXTENSIONS)}",
        )


async def save_uploaded_file_streaming(
    file: UploadFile, 
    filename: str, 
    session_id: str,
    processing_service
) -> tuple[str, str, int]:
    """
    流式保存上传的文件，避免一次性加载到内存
    
    Returns:
        tuple[file_id, file_path, file_size]
    """
    # 生成文件ID和路径
    file_id = str(uuid.uuid4())
    session_folder = os.path.join(settings.storage_path, "documents", session_id)
    os.makedirs(session_folder, exist_ok=True)
    
    file_extension = os.path.splitext(filename)[1]
    file_path = os.path.join(session_folder, f"{file_id}{file_extension}")
    
    # 流式写入文件
    chunk_size = settings.chunk_size_kb * 1024  # 转换为字节
    total_size = 0
    
    try:
        async with aiofiles.open(file_path, 'wb') as f:
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                await f.write(chunk)
                total_size += len(chunk)
                
                # 每100MB记录一次进度
                if total_size % (100 * 1024 * 1024) < chunk_size:
                    logger.info(f"已写入 {total_size / (1024 * 1024):.2f} MB")
        
        logger.info(f"文件保存完成: {file_path}, 总大小: {total_size / (1024 * 1024):.2f} MB")
        return file_id, file_path, total_size
        
    except Exception as e:
        # 清理失败的文件
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except:
                pass
        raise e


async def process_document_async(
    file_path: str, document_id: str, session_id: str, filename: str
) -> None:
    """异步处理文档，包括分块和向量化"""
    from uuid import UUID

    from app.db.session import async_session
    from app.schemas.document import DocumentUpdate

    # 使用独立的数据库会话进行异步处理
    try:
        async with async_session() as db:
            logger.info(f"开始异步处理文档: {document_id}")

            # 获取文档处理服务
            processing_service = get_document_processing_service()

            # 处理文档（提取内容）
            result = processing_service.process_document(file_path, session_id)

            logger.info(f"文档内容提取完成: {document_id}, 开始分块和向量化")

            # 进行分块和向量化处理
            try:
                # 使用同步数据库会话进行向量化存储
                from app.db.session import SessionLocal

                with SessionLocal() as sync_db:
                    vectorization_stats = (
                        processing_service.process_and_vectorize_document(
                            document_result=result,
                            document_id=document_id,
                            session_id=session_id,
                            filename=filename,
                            db_session=sync_db,
                        )
                    )

                logger.info(
                    f"文档向量化完成: {document_id}, 统计信息: {vectorization_stats}"
                )

            except Exception as vectorization_error:
                logger.error(
                    f"文档向量化失败 {document_id}: {str(vectorization_error)}"
                )
                # 即使向量化失败，也标记文档处理为完成（内容已提取）
                # 可以考虑添加一个单独的向量化状态字段

            # 更新文档状态为已完成
            await document_crud.update_document(
                db,
                UUID(document_id),
                session_id,
                DocumentUpdate(
                    processing_status="completed",
                    total_pages=result.total_pages,
                ),
            )

            logger.info(f"文档处理完成: {document_id}")

    except Exception as e:
        logger.error(f"文档处理失败 {document_id}: {str(e)}")

        # 更新文档状态为失败
        try:
            async with async_session() as db:
                await document_crud.update_document(
                    db,
                    UUID(document_id),
                    session_id,
                    DocumentUpdate(processing_status="failed"),
                )
        except Exception as update_error:
            logger.error(f"更新文档状态失败: {update_error}")


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="要上传的文档文件"),
    session_id: str = Form(..., description="聊天会话ID"),
    db: AsyncSession = Depends(get_db),
):
    """
    上传文档文件到指定会话

    - **file**: 文档文件 (PDF, DOCX, TXT, MD, RTF, HTML, XLSX, PPTX等)
    - **session_id**: 聊天会话ID，文档将关联到此会话

    返回文档ID和处理状态
    """
    try:
        # 验证文件
        if not file.filename:
            raise HTTPException(status_code=400, detail="未选择文件")

        validate_file_type(file.filename)
        
        # 注意：这里暂时跳过大小验证，因为流式上传时无法提前知道大小
        # validate_file_size(file) 

        # 获取文档处理服务
        processing_service = get_document_processing_service()

        # 检查文件类型是否支持
        if not processing_service.is_file_supported(file.filename):
            raise HTTPException(
                status_code=400, detail=f"不支持的文件类型: {file.filename}"
            )

        # 使用流式保存文件（优化：避免一次性读入内存）
        try:
            logger.info(f"开始流式保存文件: {file.filename}")
            file_id, file_path, file_size = await save_uploaded_file_streaming(
                file, file.filename, session_id, processing_service
            )
            logger.info(f"文件保存完成: {file.filename}, 大小: {file_size} bytes")
            
            # 验证文件大小
            if file_size > MAX_FILE_SIZE:
                # 删除已保存的文件
                try:
                    os.remove(file_path)
                except:
                    pass
                raise HTTPException(
                    status_code=413,
                    detail=f"文件大小超过限制。最大允许大小: {MAX_FILE_SIZE // (1024*1024)}MB"
                )
                
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"保存文件失败: {str(e)}")
            raise HTTPException(status_code=500, detail=f"保存文件失败: {str(e)}")

        # 创建文档记录
        document_data = DocumentCreate(
            session_id=session_id,
            filename=file.filename,
            file_path=file_path,
            file_size=file_size,
            file_type=os.path.splitext(file.filename.lower())[1],
        )

        try:
            document = await document_crud.create_document(db, document_data)
        except Exception as e:
            logger.error(f"创建文档记录失败: {str(e)}")
            # 清理已保存的文件
            try:
                os.remove(file_path)
            except:
                pass
            raise HTTPException(status_code=500, detail=f"创建文档记录失败: {str(e)}")

        # 启动后台文档处理任务
        background_tasks.add_task(
            process_document_async,
            file_path,
            str(document.id),
            session_id,
            file.filename,
        )

        logger.info(f"文档上传成功: {file.filename}, ID: {document.id}")

        return DocumentUploadResponse(
            document_id=document.id,
            filename=file.filename,
            status="processing",
            message="文档上传成功，正在处理中",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"文档上传失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"文档上传失败: {str(e)}")


@router.get("/session/{session_id}")
async def get_session_documents(session_id: str, db: AsyncSession = Depends(get_db)):
    """
    获取指定会话的所有文档

    - **session_id**: 会话ID

    返回文档列表
    """
    try:
        documents = await document_crud.get_documents_by_session(db, session_id)

        return {
            "session_id": session_id,
            "documents": [
                {
                    "id": str(doc.id),
                    "filename": doc.filename,
                    "file_type": doc.file_type,
                    "file_size": doc.file_size,
                    "total_pages": doc.total_pages,
                    "processing_status": doc.processing_status,
                    "created_at": doc.created_at,
                    "updated_at": doc.updated_at,
                }
                for doc in documents
            ],
            "total": len(documents),
        }

    except Exception as e:
        logger.error(f"获取会话文档失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取会话文档失败: {str(e)}")


@router.get("/{document_id}/status")
async def get_document_status(
    document_id: str, session_id: str, db: AsyncSession = Depends(get_db)
):
    """
    获取文档处理状态

    - **document_id**: 文档ID
    - **session_id**: 会话ID

    返回文档处理状态
    """
    try:
        from uuid import UUID

        document = await document_crud.get_document(db, UUID(document_id), session_id)

        if not document:
            raise HTTPException(status_code=404, detail="文档不存在")

        return {
            "document_id": str(document.id),
            "filename": document.filename,
            "processing_status": document.processing_status,
            "total_pages": document.total_pages,
            "created_at": document.created_at,
            "updated_at": document.updated_at,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取文档状态失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取文档状态失败: {str(e)}")


@router.delete("/{document_id}")
async def delete_document(
    document_id: str, session_id: str, db: AsyncSession = Depends(get_db)
):
    """
    删除指定文档及其所有相关数据

    - **document_id**: 文档ID
    - **session_id**: 会话ID

    返回删除结果
    """
    try:
        from uuid import UUID

        success = await document_crud.delete_document(db, UUID(document_id), session_id)

        if not success:
            raise HTTPException(status_code=404, detail="文档不存在")

        # 清理文件存储
        processing_service = get_document_processing_service()
        # 注意：这里可能需要根据实际的文件路径进行清理

        return {"message": "文档删除成功", "document_id": document_id}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除文档失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"删除文档失败: {str(e)}")


@router.delete("/session/{session_id}")
async def delete_session_documents(session_id: str, db: AsyncSession = Depends(get_db)):
    """
    删除指定会话的所有文档和相关数据

    - **session_id**: 会话ID

    返回删除统计信息
    """
    try:
        # 删除会话的所有文档和相关数据
        deletion_stats = await document_crud.delete_session_documents(db, session_id)

        # 清理文件存储
        processing_service = get_document_processing_service()
        try:
            # 清理会话相关的文件存储
            processing_service.cleanup_session_files(session_id)
        except Exception as cleanup_error:
            logger.warning(f"清理会话文件失败: {cleanup_error}")
            # 文件清理失败不影响数据库删除的成功

        logger.info(f"会话文档删除成功: {session_id}, 统计: {deletion_stats}")

        return {
            "message": "会话文档删除成功",
            "session_id": session_id,
            "deletion_stats": deletion_stats,
        }

    except Exception as e:
        logger.error(f"删除会话文档失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"删除会话文档失败: {str(e)}")


@router.get("/session/{session_id}/stats")
async def get_session_document_stats(
    session_id: str, db: AsyncSession = Depends(get_db)
):
    """
    获取指定会话的文档统计信息

    - **session_id**: 会话ID

    返回文档数量统计
    """
    try:
        stats = await document_crud.get_session_document_stats(db, session_id)

        return {
            "session_id": session_id,
            "stats": stats,
        }

    except Exception as e:
        logger.error(f"获取会话文档统计失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取会话文档统计失败: {str(e)}")


@router.post("/session/{session_id}/validate")
async def validate_session_data_isolation(
    session_id: str, test_session_id: str, db: AsyncSession = Depends(get_db)
):
    """
    验证会话数据隔离功能

    - **session_id**: 当前会话ID
    - **test_session_id**: 测试访问的会话ID

    返回数据隔离验证结果
    """
    try:
        # 验证数据隔离
        isolation_result = await document_crud.validate_data_isolation(
            db, session_id, test_session_id
        )

        return {
            "session_id": session_id,
            "test_session_id": test_session_id,
            "isolation_valid": isolation_result["is_isolated"],
            "details": isolation_result,
        }

    except Exception as e:
        logger.error(f"验证数据隔离失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"验证数据隔离失败: {str(e)}")


@router.get("/supported-types")
async def get_supported_file_types():
    """
    获取支持的文件类型列表

    返回支持的文件扩展名列表
    """
    try:
        processing_service = get_document_processing_service()
        supported_types = processing_service.get_supported_file_types()

        return {
            "supported_extensions": supported_types,
            "max_file_size_mb": MAX_FILE_SIZE // (1024 * 1024),
            "description": "支持的文档格式和限制",
        }

    except Exception as e:
        logger.error(f"获取支持的文件类型失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取支持的文件类型失败: {str(e)}")
