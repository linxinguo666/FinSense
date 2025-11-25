from typing import Optional

from app.models.chat import ChatMessage, ChatSession, SessionMode
from fastapi import HTTPException
from sqlalchemy import func, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload


async def get_chat_history(db: AsyncSession, session_id: int) -> list[dict]:
    try:
        result = await db.execute(
            select(ChatMessage)
            .filter(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at)
        )
        rows = result.scalars().all()
        return [{"role": row.role, "content": row.content} for row in rows]
    except Exception:
        # 回滚事务，避免 InFailedSQLTransactionError 阻塞后续查询
        try:
            await db.rollback()
        except Exception:
            pass
        raise


async def save_message_to_session(
    db: AsyncSession, session_id: int, content: str, role: str
):
    """直接向指定session保存消息"""
    new_message = ChatMessage(session_id=session_id, role=role, content=content)
    db.add(new_message)
    await db.execute(
        update(ChatSession)
        .where(ChatSession.id == session_id)
        .values(updated_at=func.now())
    )
    await db.commit()


async def update_session_title(db: AsyncSession, session_id: int, title: str):
    await db.execute(
        update(ChatSession).where(ChatSession.id == session_id).values(title=title)
    )
    await db.commit()


async def get_or_create_session(
    db: AsyncSession, user_id: int, session_id: Optional[int] = None
) -> ChatSession:
    """根据session_id获取session，如果不存在则创建新的"""
    if session_id:
        # 如果提供了session_id，先尝试查找
        result = await db.execute(
            select(ChatSession).filter(ChatSession.id == session_id)
        )
        session = result.scalar_one_or_none()

        if session:
            # 验证session是否属于该用户
            if session.user_id != user_id:
                raise ValueError("Session不属于该用户")
            return session

    # 如果没有提供session_id或session不存在，创建新的
    session = ChatSession(user_id=user_id)
    db.add(session)
    await db.commit()
    await db.refresh(session)  # 刷新以获取生成的ID
    return session


async def get_user_sessions(db: AsyncSession, user_id: int) -> list[ChatSession]:
    result = await db.execute(
        select(ChatSession)
        .filter(ChatSession.user_id == user_id)
        .order_by(ChatSession.updated_at.desc())
    )
    return result.scalars().all()


async def get_session_detail(db: AsyncSession, session_id: int):
    result = await db.execute(
        select(ChatSession)
        .options(selectinload(ChatSession.messages))
        .filter(ChatSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    return session


async def delete_session(db: AsyncSession, session_id: int, user_id: int):
    result = await db.execute(select(ChatSession).filter(ChatSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    if session.user_id != user_id:
        raise HTTPException(status_code=403, detail="会话不属于该用户")
    await db.delete(session)
    await db.commit()
    return True


# Session Mode Management Functions


async def get_or_create_session_mode(db: AsyncSession, session_id: int) -> SessionMode:
    """获取或创建会话模式记录"""
    result = await db.execute(
        select(SessionMode).filter(SessionMode.session_id == session_id)
    )
    session_mode = result.scalar_one_or_none()

    if not session_mode:
        # 创建新的会话模式记录
        session_mode = SessionMode(
            session_id=session_id, has_ever_uploaded_files=False, current_mode="normal"
        )
        db.add(session_mode)
        await db.commit()
        await db.refresh(session_mode)

    return session_mode


async def update_session_mode(
    db: AsyncSession,
    session_id: int,
    has_ever_uploaded_files: Optional[bool] = None,
    current_mode: Optional[str] = None,
) -> SessionMode:
    """更新会话模式"""
    session_mode = await get_or_create_session_mode(db, session_id)

    update_data = {"updated_at": func.now()}

    if has_ever_uploaded_files is not None:
        update_data["has_ever_uploaded_files"] = has_ever_uploaded_files

    if current_mode is not None:
        if current_mode not in ["normal", "rag"]:
            raise ValueError("current_mode must be 'normal' or 'rag'")
        update_data["current_mode"] = current_mode

    await db.execute(
        update(SessionMode)
        .where(SessionMode.session_id == session_id)
        .values(**update_data)
    )
    await db.commit()

    # 重新获取更新后的记录
    result = await db.execute(
        select(SessionMode).filter(SessionMode.session_id == session_id)
    )
    return result.scalar_one()


async def get_session_mode(db: AsyncSession, session_id: int) -> Optional[SessionMode]:
    """获取会话模式"""
    result = await db.execute(
        select(SessionMode).filter(SessionMode.session_id == session_id)
    )
    return result.scalar_one_or_none()


async def mark_session_has_uploaded_files(
    db: AsyncSession, session_id: int
) -> SessionMode:
    """标记会话曾经上传过文件，并切换到RAG模式"""
    return await update_session_mode(
        db, session_id, has_ever_uploaded_files=True, current_mode="rag"
    )


async def reset_session_mode(db: AsyncSession, session_id: int) -> SessionMode:
    """重置会话模式为初始状态（用于新会话）"""
    return await update_session_mode(
        db, session_id, has_ever_uploaded_files=False, current_mode="normal"
    )
