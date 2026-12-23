import logging
from threading import Lock
from time import monotonic

from fastapi import Depends, FastAPI, HTTPException

from src.api.llm_api import ask_llm
from src.app.auth import current_user
from src.db import aichat
from src.model.AiChatModel import AiChatModel

app = FastAPI()
logger = logging.getLogger(__name__)
recent_users: dict[str, float] = {}
rate_lock = Lock()
cooldown_seconds = 5
max_recent_users = 4096
history_char_limit = 8000


def reserve_chat_request(user_id: str):
    with rate_lock:
        now = monotonic()
        expired = [key for key, until in recent_users.items() if until <= now]
        for key in expired:
            del recent_users[key]
        if user_id in recent_users or len(recent_users) >= max_recent_users:
            raise HTTPException(429, "Please wait before sending another question.",
                                headers={"Retry-After": str(cooldown_seconds)})
        recent_users[user_id] = now + cooldown_seconds


@app.post("/")
def chat(chat_model: AiChatModel, user_id: str = Depends(current_user)):
    question = chat_model.question.strip()
    if not question:
        raise HTTPException(422, "A question is required.")
    reserve_chat_request(user_id)

    history = aichat.list_chat(user_id, 15)
    recent_messages = "\n".join(
        f"사용자: {(row.get('question') or '')[:history_char_limit]}\n"
        f"AI: {(row.get('answer') or '')[:history_char_limit]}"
        for row in history
    )[:history_char_limit]
    prompt = (
        "너는 한국어로 친절하게 답하는 도우미야.\n"
        f"최근 대화 (최신 순):\n{recent_messages}\n\n"
        f"현재 질문:\n{question}"
    )
    try:
        answer = ask_llm(prompt, "gemini")
    except Exception as error:
        logger.warning("Chat provider failed (%s)", type(error).__name__)
        raise HTTPException(502, "The model provider could not answer.") from None
    aichat.create_chat(user_id, question, answer["answer"], answer["model"])
    return answer["answer"]
