"""
FinSage AI — RAG-Powered AI Financial Assistant & Voice Router
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.chatbot.rag_service import SUGGESTED_QUESTIONS, process_chat_message
from app.chatbot.voice_service import synthesize_speech_mp3, transcribe_audio_bytes
from app.core.config import settings
from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models.engagement import ChatConversation, ChatMessage
from app.models.user import User
from app.schemas.features import ChatRequest, TTSRequest

router = APIRouter(prefix="/api/v1/chat", tags=["AI Financial Assistant"])


@router.post("")
def send_chat_message(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return process_chat_message(
        db=db,
        user_id=current_user.id,
        message=payload.message.strip(),
        conversation_id=payload.conversation_id,
    )


@router.get("/history")
def get_chat_history(
    conversation_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    convs = (
        db.query(ChatConversation)
        .filter(ChatConversation.user_id == current_user.id)
        .order_by(ChatConversation.updated_at.desc())
        .limit(20)
        .all()
    )
    active_conv = None
    if conversation_id:
        active_conv = next((c for c in convs if c.id == conversation_id), None)
    elif convs:
        active_conv = convs[0]

    messages = []
    if active_conv:
        rows = (
            db.query(ChatMessage)
            .filter(ChatMessage.conversation_id == active_conv.id, ChatMessage.user_id == current_user.id)
            .order_by(ChatMessage.created_at.asc())
            .all()
        )
        messages = [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "intent": m.intent,
                "created_at": m.created_at.isoformat(),
            }
            for m in rows
        ]

    return {
        "conversations": [
            {"id": c.id, "title": c.title, "updated_at": c.updated_at.isoformat()}
            for c in convs
        ],
        "active_conversation_id": active_conv.id if active_conv else None,
        "messages": messages,
    }


@router.get("/suggestions")
def get_suggestions(_: User = Depends(get_current_user)):
    return {"suggestions": SUGGESTED_QUESTIONS}


@router.post("/voice/transcribe")
async def transcribe_voice(
    file: UploadFile = File(...),
    _: User = Depends(get_current_user),
):
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Audio file is empty")
    if len(audio_bytes) > settings.max_upload_bytes:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Audio file too large")

    try:
        text, engine = transcribe_audio_bytes(audio_bytes, filename=file.filename or "recording.webm")
        return {"transcript": text, "engine": engine}
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Speech transcription failed: {exc}")


@router.post("/voice/speak")
def speak_response(
    payload: TTSRequest,
    _: User = Depends(get_current_user),
):
    try:
        mp3_bytes = synthesize_speech_mp3(payload.text)
        return Response(content=mp3_bytes, media_type="audio/mpeg")
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=f"TTS unavailable: {exc}")
