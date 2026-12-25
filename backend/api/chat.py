import json
import logging
import queue
import threading
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.database import get_db, SessionLocal
from backend.models.user import User
from backend.services.auth import get_current_user
from backend.agent.orchestrator import process_agent_message

router = APIRouter(prefix="/api/chat", tags=["chat"])

class ChatMessageRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None

@router.post("/message")
def send_chat_message(
    req: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not req.message or not req.message.strip():
        raise HTTPException(status_code=400, detail="Message content cannot be empty.")

    res = process_agent_message(
        user=current_user,
        user_text=req.message.strip(),
        conversation_id=req.conversation_id,
        db=db
    )
    return res


@router.post("/message/stream")
def send_chat_message_stream(
    req: ChatMessageRequest,
    current_user: User = Depends(get_current_user),
):
    if not req.message or not req.message.strip():
        raise HTTPException(status_code=400, detail="Message content cannot be empty.")

    user_id = current_user.id
    events: queue.Queue = queue.Queue()
    finished = object()

    def run_agent():
        try:
            with SessionLocal() as worker_db:
                user = worker_db.query(User).filter(User.id == user_id).first()
                if not user:
                    raise HTTPException(status_code=401, detail="Authenticated user no longer exists.")
                process_agent_message(
                    user=user,
                    user_text=req.message.strip(),
                    conversation_id=req.conversation_id,
                    db=worker_db,
                    emit=events.put,
                )
        except Exception as error:
            logging.exception("Streaming chat request failed")
            events.put({"type": "error", "message": str(error)})
        finally:
            events.put(finished)

    def event_stream():
        threading.Thread(target=run_agent, daemon=True).start()
        while True:
            event = events.get()
            if event is finished:
                break
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
