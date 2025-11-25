"""
会话管理 API 端点
"""

import logging
from typing import Dict

from app.crud.document import document_crud
from app.db.session import get_db
from app.services.service_manager import get_document_processing_service
from app.services.session_cleanup_service import get_session_cleanup_service
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.delete("/{session_id}")
async def delete_session(
    session_id: int,
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    删除指定会话及其所有相关数据

    - **session_id**: 会话ID
    - **user_id**: 用户ID

    返回删除统计信息
    """
    try:
        # 使用会话清理服务进行完整清理
        cleanup_service = get_session_cleanup_service()
        cleanup_stats = await cleanup_service.cleanup_session_by_id(session_id, user_id)

        logger.info(f"会话删除成功: {session_id}, 统计: {cleanup_stats}")

        return {
            "message": "会话删除成功",
            "session_id": session_id,
            "cleanup_stats": cleanup_stats,
        }

    except Exception as e:
        logger.error(f"删除会话失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"删除会话失败: {str(e)}")


@router.get("/{session_id}/documents/stats")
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
            "document_stats": stats,
        }

    except Exception as e:
        logger.error(f"获取会话文档统计失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取会话文档统计失败: {str(e)}")


@router.post("/{session_id}/validate-isolation")
async def validate_session_data_isolation(
    session_id: str,
    test_session_id: str,
    db: AsyncSession = Depends(get_db),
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
            "validation_details": isolation_result,
        }

    except Exception as e:
        logger.error(f"验证数据隔离失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"验证数据隔离失败: {str(e)}")


@router.get("/cleanup/status")
async def get_cleanup_service_status():
    """
    获取会话清理服务状态

    返回清理服务的运行状态和统计信息
    """
    try:
        cleanup_service = get_session_cleanup_service()
        status = await cleanup_service.get_cleanup_stats()

        return {
            "cleanup_service_status": status,
        }

    except Exception as e:
        logger.error(f"获取清理服务状态失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取清理服务状态失败: {str(e)}")


@router.post("/cleanup/run")
async def run_manual_cleanup():
    """
    手动执行过期会话清理

    返回清理结果统计
    """
    try:
        cleanup_service = get_session_cleanup_service()
        cleanup_stats = await cleanup_service.cleanup_expired_sessions()

        return {
            "message": "手动清理完成",
            "cleanup_stats": cleanup_stats,
        }

    except Exception as e:
        logger.error(f"手动清理失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"手动清理失败: {str(e)}")


@router.post("/cleanup/start")
async def start_cleanup_scheduler():
    """
    启动自动清理调度器

    返回启动结果
    """
    try:
        cleanup_service = get_session_cleanup_service()
        await cleanup_service.start_cleanup_scheduler()

        return {
            "message": "自动清理调度器已启动",
            "status": "running",
        }

    except Exception as e:
        logger.error(f"启动清理调度器失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"启动清理调度器失败: {str(e)}")


@router.post("/cleanup/stop")
async def stop_cleanup_scheduler():
    """
    停止自动清理调度器

    返回停止结果
    """
    try:
        cleanup_service = get_session_cleanup_service()
        await cleanup_service.stop_cleanup_scheduler()

        return {
            "message": "自动清理调度器已停止",
            "status": "stopped",
        }

    except Exception as e:
        logger.error(f"停止清理调度器失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"停止清理调度器失败: {str(e)}")
