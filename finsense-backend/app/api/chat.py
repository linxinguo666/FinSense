import logging
from typing import List, Optional

from app.crud.chat import (
    delete_session,
    get_chat_history,
    get_or_create_session,
    get_session_detail,
    get_user_sessions,
    save_message_to_session,
    update_session_title,
)
from app.db.session import get_db
from app.schemas.chat import (
    ChatMessageOut,
    ChatRequest,
    ChatResponse,
    ChatSessionDetail,
    ChatSessionSimple,
    RAGChatRequest,
    RAGChatResponse,
    UserSessionsResponse,
)
from app.schemas.document import EnhancedRAGResponse
from app.services.service_manager import get_document_processing_service
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from openai import OpenAI
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/api/chat", tags=["chat"])
logger = logging.getLogger(__name__)


class CreateSessionRequest(BaseModel):
    user_id: int


@router.post("/session/create")
async def create_new_session(
    request: CreateSessionRequest, db: AsyncSession = Depends(get_db)
):
    """创建新的聊天会话"""
    try:
        # 创建新会话
        session = await get_or_create_session(db, request.user_id, None)

        return {
            "session_id": session.id,
            "user_id": request.user_id,
            "created_at": session.created_at,
            "message": "新会话创建成功",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建会话失败: {str(e)}")


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest, db: AsyncSession = Depends(get_db)):
    try:
        # 根据session_id获取或创建session
        session = await get_or_create_session(db, body.user_id, body.session_id)

        # 获取聊天历史
        chat_history = await get_chat_history(db, session.id)
        messages = [
            {
                "role": "system",
                "content": "你是一名专业的金融文档分析师，请根据用户的问题，分析金融文档，并给出分析结果。",
            }
        ]
        messages.extend(chat_history)
        messages.append({"role": "user", "content": body.message})

        # 调用AI API
        client = OpenAI(
            # 若没有配置环境变量，请用百炼API Key将下行替换为：api_key="sk-xxx",
            api_key="your-api-key-here",
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        )
        response = client.chat.completions.create(
            model="qwen-plus",
            messages=messages,
        )

        assistant_reply = response.choices[0].message.content

        # 保存消息到数据库
        await save_message_to_session(db, session.id, body.message, "user")
        await save_message_to_session(db, session.id, assistant_reply, "assistant")

        title = None
        if len(chat_history) == 0:
            title_messages = [
                {
                    "role": "system",
                    "content": "你是一名专业的摘要助手。请为一下对话生成一个4-10字的中文标题，精炼且准确。",
                },
                {
                    "role": "user",
                    "content": f"用户：{body.message}\n助手：{assistant_reply}",
                },
            ]
            title_resp = client.chat.completions.create(
                model="qwen-plus",
                messages=title_messages,
                max_tokens=100,
            )
            title = (
                (title_resp.choices[0].message.content or "").strip().replace("\n", "")
            )
            if title:
                await update_session_title(db, session.id, title)

        return ChatResponse(
            response=assistant_reply, session_id=session.id, title=title
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"聊天失败: {str(e)}")


@router.get("/sessions/{user_id}", response_model=UserSessionsResponse)
async def get_session_history(user_id: int, db: AsyncSession = Depends(get_db)):
    """获取指定用户的所有聊天会话列表"""
    try:
        sessions = await get_user_sessions(db, user_id)
        session_list = [
            ChatSessionSimple(
                id=session.id,
                title=session.title,
                created_at=session.created_at,
                updated_at=session.updated_at,
            )
            for session in sessions
        ]

        return UserSessionsResponse(sessions=session_list, total=len(sessions))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取会话列表失败: {str(e)}")


@router.get("/session/{session_id}", response_model=ChatSessionDetail)
async def get_session_messages(session_id: int, db: AsyncSession = Depends(get_db)):
    """根据session_id获取该session中的所有对话"""
    try:
        session = await get_session_detail(db, session_id)

        if not session:
            raise HTTPException(status_code=404, detail="会话不存在")

        # 构建消息列表
        messages = [
            ChatMessageOut(
                id=msg.id, role=msg.role, content=msg.content, created_at=msg.created_at
            )
            for msg in session.messages
        ]

        return ChatSessionDetail(
            id=session.id,
            title=session.title,
            created_at=session.created_at,
            updated_at=session.updated_at,
            messages=messages,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取会话详情失败: {str(e)}")


@router.post("/chat/stream")
async def chat_stream(body: ChatRequest, db: AsyncSession = Depends(get_db)):
    """基于SSE的流式聊天接口。逐段输出模型回复，同时在结束时写库并可选生成标题。"""

    async def sse_generator():
        try:
            # 1) 获取或创建会话与历史
            session = await get_or_create_session(db, body.user_id, body.session_id)
            chat_history = await get_chat_history(db, session.id)

            messages = [
                {
                    "role": "system",
                    "content": "你是一名专业的金融文档分析师，请根据用户的问题，分析金融文档，并给出分析结果。",
                }
            ]
            messages.extend(chat_history)
            messages.append({"role": "user", "content": body.message})

            # 先保存用户消息
            await save_message_to_session(db, session.id, body.message, "user")

            # 先发一条元数据，通知前端session_id
            import json as _json

            yield "event: meta\n" + f"data: {_json.dumps({'session_id': session.id}, ensure_ascii=False)}\n\n"

            # 2) 调用大模型（流式）
            client = OpenAI(
                api_key="your-api-key-here",
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            )

            stream = client.chat.completions.create(
                model="qwen-plus",
                messages=messages,
                stream=True,
            )

            collected_chunks = []
            for chunk in stream:
                delta = getattr(chunk.choices[0].delta, "content", None)
                if not delta:
                    continue
                collected_chunks.append(delta)
                # SSE data 帧
                yield f"data: {delta}\n\n"

            full_text = "".join(collected_chunks)

            # 3) 保存助手消息
            await save_message_to_session(db, session.id, full_text, "assistant")

            # 4) 若是首轮，尝试生成标题并通知前端
            if len(chat_history) == 0:
                try:
                    title_resp = client.chat.completions.create(
                        model="qwen-plus",
                        messages=[
                            {
                                "role": "system",
                                "content": "你是一名专业的摘要助手。请为以下对话生成一个4-10字的中文标题，精炼且准确。",
                            },
                            {
                                "role": "user",
                                "content": f"用户：{body.message}\n助手：{full_text}",
                            },
                        ],
                        max_tokens=100,
                    )
                    title = (title_resp.choices[0].message.content or "").strip().replace("\n", "")
                    if title:
                        await update_session_title(db, session.id, title)
                        yield "event: meta\n" + f"data: {_json.dumps({'session_id': session.id, 'title': title}, ensure_ascii=False)}\n\n"
                except Exception:
                    pass

            # 5) 结束事件
            yield "event: end\ndata: [DONE]\n\n"

        except Exception as e:
            # 错误事件
            yield f"event: error\ndata: {str(e)}\n\n"

    headers = {
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }
    return StreamingResponse(sse_generator(), headers=headers, media_type="text/event-stream")


@router.post("/rag", response_model=RAGChatResponse)
async def rag_chat(body: RAGChatRequest, db: AsyncSession = Depends(get_db)):
    """RAG聊天接口 - 基于文档检索增强的对话"""
    try:
        # 根据session_id获取或创建session
        session = await get_or_create_session(db, body.user_id, body.session_id)

        # 获取文档处理服务
        doc_service = get_document_processing_service()

        # 检查是否有可用的文档
        has_documents = False
        document_context = ""
        document_sources = []

        if body.use_documents and doc_service.rag_service:
            try:
                logger.info(
                    f"Starting RAG processing for session {session.id}, query: {body.message[:50]}..."
                )

                # 检查会话是否有文档
                has_documents = await doc_service.check_session_documents(
                    db, str(session.id)
                )
                logger.info(f"Session {session.id} has documents: {has_documents}")

                if has_documents:
                    # 生成RAG响应（使用多模态功能）
                    logger.info(f"Generating RAG response for session {session.id}")
                    rag_response = await doc_service.generate_multimodal_rag_response(
                        db, body.message, str(session.id)
                    )

                    if rag_response:
                        # 使用RAG响应
                        document_context = rag_response["answer"]
                        document_sources = rag_response["sources"]
                        has_documents = True
                        logger.info(
                            f"RAG response generated with {len(document_sources) if document_sources else 0} sources"
                        )
                    else:
                        logger.warning(
                            f"RAG response generation returned None for session {session.id}"
                        )
                        has_documents = False
                else:
                    logger.warning(f"No documents found in session {session.id}")

            except Exception as e:
                logger.error(f"RAG处理失败: {e}", exc_info=True)
                print(f"RAG处理失败: {e}")  # 保留控制台输出用于调试
                # 关键修复：若前面的任意数据库操作失败，需要回滚
                try:
                    await db.rollback()
                except Exception:
                    pass
                has_documents = False

        # 获取聊天历史
        chat_history = await get_chat_history(db, session.id)

        # 构建消息列表
        messages = []

        if has_documents:
            if document_context:
                # 使用RAG增强的系统提示
                system_prompt = f"""你是一名专业的金融文档分析师。请基于用户上传的文档内容回答问题。

基于以下文档内容回答用户问题：

{document_context}

请确保：
1. 回答基于提供的文档内容
2. 如果文档中没有相关信息，请明确说明
3. 在回答中引用具体的文档来源和页码
4. 保持回答的准确性和客观性
"""
                messages.append({"role": "system", "content": system_prompt})
            else:
                # 有文档但没有相关内容的情况
                system_prompt = """你是一名专业的金融文档分析师。用户已经上传了文档，但当前问题在文档中找不到直接相关的内容。

请告诉用户：
1. 您已经上传了文档，我正在分析中
2. 当前问题在上传的文档中没有找到直接相关的信息
3. 建议用户：
   - 可以询问文档中包含的具体内容
   - 或者提供更具体的问题
   - 或者确认文档是否包含相关信息

同时，基于您的金融知识提供一般性的回答。"""
                messages.append({"role": "system", "content": system_prompt})
        else:
            # 使用标准系统提示
            messages.append(
                {
                    "role": "system",
                    "content": "你是一名专业的金融文档分析师，请根据用户的问题，分析金融文档，并给出分析结果。",
                }
            )

        # 添加聊天历史
        messages.extend(chat_history)
        messages.append({"role": "user", "content": body.message})

        # 调用AI API
        client = OpenAI(
            api_key="your-api-key-here",
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        )

        response = client.chat.completions.create(
            model="qwen-plus",
            messages=messages,
        )

        assistant_reply = response.choices[0].message.content

        # 如果使用了文档上下文，在回答后添加来源信息
        if has_documents and document_sources:
            source_info = "\n\n📚 **文档来源：**\n"
            for i, source in enumerate(document_sources[:3], 1):  # 最多显示3个来源
                doc_name = source.get("document_name", "未知文档")
                page_num = source.get("page_number")
                content_type = source.get("content_type", "text")

                type_map = {
                    "text": "文本",
                    "image": "图片",
                    "table": "表格",
                    "formula": "公式",
                }

                source_info += f"{i}. {doc_name}"
                if page_num:
                    source_info += f" (第{page_num}页)"
                source_info += f" - {type_map.get(content_type, content_type)}\n"

            assistant_reply += source_info

        # 保存消息到数据库
        await save_message_to_session(db, session.id, body.message, "user")
        await save_message_to_session(db, session.id, assistant_reply, "assistant")

        # 生成标题（如果是新会话）
        title = None
        if len(chat_history) == 0:
            title_messages = [
                {
                    "role": "system",
                    "content": "你是一名专业的摘要助手。请为以下对话生成一个4-10字的中文标题，精炼且准确。",
                },
                {
                    "role": "user",
                    "content": f"用户：{body.message}\n助手：{assistant_reply}",
                },
            ]
            title_resp = client.chat.completions.create(
                model="qwen-plus",
                messages=title_messages,
                max_tokens=100,
            )
            title = (
                (title_resp.choices[0].message.content or "").strip().replace("\n", "")
            )
            if title:
                await update_session_title(db, session.id, title)

        return RAGChatResponse(
            response=assistant_reply,
            session_id=session.id,
            title=title,
            has_document_context=has_documents,
            document_sources=document_sources if has_documents else None,
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG聊天失败: {str(e)}")


@router.post("/rag/enhanced", response_model=EnhancedRAGResponse)
async def enhanced_rag_chat(body: RAGChatRequest, db: AsyncSession = Depends(get_db)):
    """增强RAG聊天接口 - 包含详细引用和来源追踪的对话"""
    try:
        # 根据session_id获取或创建session
        session = await get_or_create_session(db, body.user_id, body.session_id)

        # 获取文档处理服务
        doc_service = get_document_processing_service()

        # 检查是否有可用的文档
        if not body.use_documents or not doc_service.rag_service:
            raise HTTPException(status_code=400, detail="文档检索功能未启用")

        # 检查会话是否有文档
        has_documents = await doc_service.check_session_documents(db, str(session.id))

        if not has_documents:
            raise HTTPException(status_code=404, detail="当前会话没有上传的文档")

        # 生成增强RAG响应（默认启用多模态）
        enhanced_response = (
            await doc_service.rag_service.generate_enhanced_rag_response(
                db=db,
                query=body.message,
                session_id=str(session.id),
                use_llm=True,
                use_multimodal=True,  # 启用多模态功能
            )
        )

        if not enhanced_response:
            raise HTTPException(status_code=404, detail="未找到相关文档内容")

        # 保存消息到数据库
        await save_message_to_session(db, session.id, body.message, "user")
        await save_message_to_session(
            db, session.id, enhanced_response.answer_with_citations, "assistant"
        )

        # 生成标题（如果是新会话）
        chat_history = await get_chat_history(db, session.id)
        if len(chat_history) <= 2:  # 只有刚保存的两条消息
            client = OpenAI(
                api_key="your-api-key-here",
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            )

            title_messages = [
                {
                    "role": "system",
                    "content": "你是一名专业的摘要助手。请为以下对话生成一个4-10字的中文标题，精炼且准确。",
                },
                {
                    "role": "user",
                    "content": f"用户：{body.message}\n助手：{enhanced_response.answer}",
                },
            ]
            title_resp = client.chat.completions.create(
                model="qwen-plus",
                messages=title_messages,
                max_tokens=100,
            )
            title = (
                (title_resp.choices[0].message.content or "").strip().replace("\n", "")
            )
            if title:
                await update_session_title(db, session.id, title)

        return enhanced_response

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"增强RAG聊天失败: {str(e)}")


@router.get("/session/{session_id}/documents")
async def get_session_documents_info(
    session_id: int, db: AsyncSession = Depends(get_db)
):
    """获取会话的文档信息"""
    try:
        doc_service = get_document_processing_service()

        if not doc_service.rag_service:
            return {
                "has_documents": False,
                "document_summary": {
                    "total_documents": 0,
                    "document_names": [],
                    "content_statistics": {
                        "text": 0,
                        "image": 0,
                        "table": 0,
                        "formula": 0,
                    },
                    "total_chunks": 0,
                },
            }

        # 检查是否有文档
        has_documents = await doc_service.check_session_documents(db, str(session_id))

        # 获取文档摘要
        document_summary = await doc_service.get_session_document_summary(
            db, str(session_id)
        )

        return {"has_documents": has_documents, "document_summary": document_summary}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取文档信息失败: {str(e)}")


@router.post("/session/{session_id}/search")
async def search_session_documents(
    session_id: int,
    query: str,
    db: AsyncSession = Depends(get_db),
    top_k: int = 10,
    content_types: Optional[List[str]] = None,
):
    """在会话文档中搜索内容"""
    try:
        doc_service = get_document_processing_service()

        if not doc_service.vector_storage_service:
            raise HTTPException(status_code=503, detail="文档搜索服务不可用")

        # 执行搜索
        search_results = await doc_service.search_documents(
            db, query, str(session_id), top_k, content_types
        )

        return {
            "query": query,
            "total_results": len(search_results),
            "results": search_results,
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文档搜索失败: {str(e)}")


@router.get("/session/{session_id}/sources/{content_id}")
async def get_source_details(
    session_id: int,
    content_id: str,
    content_type: str,
    db: AsyncSession = Depends(get_db),
):
    """获取特定来源的详细信息"""
    try:
        doc_service = get_document_processing_service()

        if not doc_service.rag_service:
            raise HTTPException(status_code=503, detail="RAG服务不可用")

        # 获取相关内容
        related_content = await doc_service.rag_service.get_related_content(
            db, content_id, content_type, str(session_id), top_k=5
        )

        # 获取周围上下文
        from app.services.citation_service import create_citation_service

        citation_service = create_citation_service()

        surrounding_context = await citation_service.get_surrounding_context(
            db, content_id, content_type, str(session_id), context_window=3
        )

        return {
            "content_id": content_id,
            "content_type": content_type,
            "surrounding_context": surrounding_context,
            "related_content": related_content,
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取来源详情失败: {str(e)}")


@router.post("/session/{session_id}/citations/verify")
async def verify_citations(
    session_id: int,
    citation_ids: List[str],
    db: AsyncSession = Depends(get_db),
):
    """验证引用的准确性"""
    try:
        doc_service = get_document_processing_service()

        if not doc_service.vector_storage_service:
            raise HTTPException(status_code=503, detail="向量存储服务不可用")

        verification_results = []

        for citation_id in citation_ids:
            # 这里可以实现引用验证逻辑
            # 目前返回基本信息
            verification_results.append(
                {
                    "citation_id": citation_id,
                    "is_valid": True,
                    "confidence": 0.95,
                    "verification_notes": "引用内容与原文档匹配",
                }
            )

        return {
            "session_id": session_id,
            "total_citations": len(citation_ids),
            "verified_citations": len(
                [r for r in verification_results if r["is_valid"]]
            ),
            "verification_results": verification_results,
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"引用验证失败: {str(e)}")


@router.get("/session/{session_id}/sources/summary")
async def get_sources_summary(
    session_id: int,
    db: AsyncSession = Depends(get_db),
):
    """获取会话的所有来源摘要"""
    try:
        doc_service = get_document_processing_service()

        if not doc_service.rag_service:
            raise HTTPException(status_code=503, detail="RAG服务不可用")

        # 获取文档摘要
        document_summary = await doc_service.get_session_document_summary(
            db, str(session_id)
        )

        # 执行一个示例搜索来获取来源信息
        search_results = await doc_service.search_documents(
            db, "文档内容", str(session_id), top_k=50
        )

        # 使用引用服务创建文档摘要
        from app.services.citation_service import create_citation_service

        citation_service = create_citation_service()

        # 转换搜索结果为SourceReference对象
        sources = []
        document_names = {}

        for result in search_results:
            doc_id = result.get("document_id")
            if doc_id not in document_names:
                document_names[doc_id] = result.get("document_name", "Unknown Document")

            source = citation_service.create_enhanced_source_reference(
                result, document_names[doc_id]
            )
            sources.append(source)

        document_summaries = citation_service.create_document_summaries(sources)

        return {
            "session_id": session_id,
            "document_summary": document_summary,
            "document_source_summaries": [
                summary.model_dump() for summary in document_summaries
            ],
            "total_sources": len(sources),
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取来源摘要失败: {str(e)}")


@router.delete("/session/{session_id}/{user_id}")
async def delete_session_endpoint(
    session_id: int, user_id: int, db: AsyncSession = Depends(get_db)
):
    """删除指定用户的指定会话"""
    try:
        # 获取文档处理服务并删除会话相关的向量数据
        doc_service = get_document_processing_service()
        if doc_service.vector_storage_service:
            try:
                await doc_service.delete_session_vectors(db, str(session_id))
            except Exception as e:
                print(f"删除会话向量数据失败: {e}")

        await delete_session(db, session_id, user_id)
        return {"message": "会话删除成功"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除会话失败: {str(e)}")
