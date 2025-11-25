"""
会话清理服务 - 自动清理过期会话和相关数据
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List

from app.crud.chat import delete_session as delete_chat_session
from app.crud.document import document_crud
from app.db.session import async_session
from app.models.chat import ChatSession
from app.services.service_manager import get_document_processing_service
from sqlalchemy import select

logger = logging.getLogger(__name__)


class SessionCleanupService:
    """会话清理服务"""

    def __init__(self, cleanup_interval_hours: int = 24, session_expiry_days: int = 30):
        """
        初始化会话清理服务

        Args:
            cleanup_interval_hours: 清理任务执行间隔（小时）
            session_expiry_days: 会话过期天数
        """
        self.cleanup_interval_hours = cleanup_interval_hours
        self.session_expiry_days = session_expiry_days
        self.is_running = False
        self._cleanup_task = None

    async def start_cleanup_scheduler(self):
        """启动自动清理调度器"""
        if self.is_running:
            logger.warning("会话清理调度器已在运行")
            return

        self.is_running = True
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())
        logger.info(
            f"会话清理调度器已启动，清理间隔: {self.cleanup_interval_hours}小时，"
            f"会话过期时间: {self.session_expiry_days}天"
        )

    async def stop_cleanup_scheduler(self):
        """停止自动清理调度器"""
        if not self.is_running:
            return

        self.is_running = False
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

        logger.info("会话清理调度器已停止")

    async def _cleanup_loop(self):
        """清理循环"""
        while self.is_running:
            try:
                await self.cleanup_expired_sessions()
                await asyncio.sleep(self.cleanup_interval_hours * 3600)  # 转换为秒
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"会话清理任务执行失败: {str(e)}")
                # 出错后等待较短时间再重试
                await asyncio.sleep(300)  # 5分钟后重试

    async def cleanup_expired_sessions(self) -> Dict[str, int]:
        """清理过期会话"""
        logger.info("开始清理过期会话")

        try:
            async with async_session() as db:
                # 计算过期时间
                expiry_date = datetime.utcnow() - timedelta(
                    days=self.session_expiry_days
                )

                # 查找过期的会话
                result = await db.execute(
                    select(ChatSession).where(ChatSession.updated_at < expiry_date)
                )
                expired_sessions = result.scalars().all()

                cleanup_stats = {
                    "expired_sessions_found": len(expired_sessions),
                    "sessions_cleaned": 0,
                    "documents_cleaned": 0,
                    "chunks_cleaned": 0,
                    "images_cleaned": 0,
                    "tables_cleaned": 0,
                    "formulas_cleaned": 0,
                    "errors": 0,
                }

                # 清理每个过期会话
                for session in expired_sessions:
                    try:
                        # 清理文档数据
                        session_id_str = str(session.id)
                        document_stats = await document_crud.delete_session_documents(
                            db, session_id_str
                        )

                        # 清理文件存储
                        try:
                            processing_service = get_document_processing_service()
                            processing_service.cleanup_session_files(session_id_str)
                        except Exception as file_cleanup_error:
                            logger.warning(
                                f"清理会话文件失败 {session_id_str}: {file_cleanup_error}"
                            )

                        # 删除聊天会话（这会级联删除消息）
                        await delete_chat_session(db, session.id, session.user_id)

                        # 更新统计
                        cleanup_stats["sessions_cleaned"] += 1
                        cleanup_stats["documents_cleaned"] += document_stats.get(
                            "documents", 0
                        )
                        cleanup_stats["chunks_cleaned"] += document_stats.get(
                            "chunks", 0
                        )
                        cleanup_stats["images_cleaned"] += document_stats.get(
                            "images", 0
                        )
                        cleanup_stats["tables_cleaned"] += document_stats.get(
                            "tables", 0
                        )
                        cleanup_stats["formulas_cleaned"] += document_stats.get(
                            "formulas", 0
                        )

                        logger.info(
                            f"已清理过期会话: {session.id}, 用户: {session.user_id}, "
                            f"最后更新: {session.updated_at}"
                        )

                    except Exception as session_cleanup_error:
                        logger.error(
                            f"清理会话失败 {session.id}: {session_cleanup_error}"
                        )
                        cleanup_stats["errors"] += 1

                logger.info(f"会话清理完成，统计信息: {cleanup_stats}")
                return cleanup_stats

        except Exception as e:
            logger.error(f"清理过期会话失败: {str(e)}")
            raise

    async def cleanup_session_by_id(
        self, session_id: int, user_id: int
    ) -> Dict[str, int]:
        """手动清理指定会话"""
        logger.info(f"手动清理会话: {session_id}")

        try:
            async with async_session() as db:
                # 清理文档数据
                session_id_str = str(session_id)
                document_stats = await document_crud.delete_session_documents(
                    db, session_id_str
                )

                # 清理文件存储
                try:
                    processing_service = get_document_processing_service()
                    processing_service.cleanup_session_files(session_id_str)
                except Exception as file_cleanup_error:
                    logger.warning(
                        f"清理会话文件失败 {session_id_str}: {file_cleanup_error}"
                    )

                # 删除聊天会话
                await delete_chat_session(db, session_id, user_id)

                cleanup_stats = {
                    "sessions_cleaned": 1,
                    "documents_cleaned": document_stats.get("documents", 0),
                    "chunks_cleaned": document_stats.get("chunks", 0),
                    "images_cleaned": document_stats.get("images", 0),
                    "tables_cleaned": document_stats.get("tables", 0),
                    "formulas_cleaned": document_stats.get("formulas", 0),
                }

                logger.info(f"会话清理完成: {session_id}, 统计信息: {cleanup_stats}")
                return cleanup_stats

        except Exception as e:
            logger.error(f"清理会话失败 {session_id}: {str(e)}")
            raise

    async def get_cleanup_stats(self) -> Dict[str, any]:
        """获取清理服务状态"""
        try:
            # 使用 asyncio.create_task 来避免事件循环冲突
            async def _get_stats():
                async with async_session() as db:
                    # 计算过期时间
                    expiry_date = datetime.utcnow() - timedelta(
                        days=self.session_expiry_days
                    )

                    # 统计过期会话数量
                    result = await db.execute(
                        select(ChatSession).where(ChatSession.updated_at < expiry_date)
                    )
                    expired_sessions = result.scalars().all()

                    # 统计总会话数量
                    total_result = await db.execute(select(ChatSession))
                    total_sessions = len(total_result.scalars().all())

                    return {
                        "is_running": self.is_running,
                        "cleanup_interval_hours": self.cleanup_interval_hours,
                        "session_expiry_days": self.session_expiry_days,
                        "total_sessions": total_sessions,
                        "expired_sessions": len(expired_sessions),
                        "next_cleanup": "运行中" if self.is_running else "已停止",
                    }

            # 尝试在当前事件循环中执行，如果失败则返回基本状态
            try:
                return await _get_stats()
            except RuntimeError as runtime_error:
                if "Event loop is closed" in str(
                    runtime_error
                ) or "different loop" in str(runtime_error):
                    logger.warning(f"事件循环问题，返回基本状态: {runtime_error}")
                    return {
                        "is_running": self.is_running,
                        "cleanup_interval_hours": self.cleanup_interval_hours,
                        "session_expiry_days": self.session_expiry_days,
                        "total_sessions": "无法获取",
                        "expired_sessions": "无法获取",
                        "next_cleanup": "运行中" if self.is_running else "已停止",
                        "note": "由于事件循环问题，无法获取详细统计",
                    }
                else:
                    raise

        except Exception as e:
            logger.error(f"获取清理统计失败: {str(e)}")
            return {
                "is_running": self.is_running,
                "error": str(e),
            }


# 全局会话清理服务实例
session_cleanup_service = SessionCleanupService()


async def start_session_cleanup():
    """启动会话清理服务"""
    await session_cleanup_service.start_cleanup_scheduler()


async def stop_session_cleanup():
    """停止会话清理服务"""
    await session_cleanup_service.stop_cleanup_scheduler()


def get_session_cleanup_service() -> SessionCleanupService:
    """获取会话清理服务实例"""
    return session_cleanup_service
