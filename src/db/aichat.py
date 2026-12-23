from uuid import uuid4

from src.api.db_api import get_client
from src.db.operations import database_operation


@database_operation
def create_chat(user_id, question, answer, model):
    record = {
        "id": str(uuid4()),
        "user_id": user_id,
        "question": question,
        "answer": answer,
        "model": model,
    }
    return get_client().table("aichat").insert(record).execute().data[0]


@database_operation
def list_chat(user_id, limit=10):
    if not user_id:
        raise ValueError("A user ID is required.")
    return (
        get_client().table("aichat").select("question,answer").eq("user_id", user_id)
        .order("created_at", desc=True).order("id", desc=True).limit(limit).execute().data
    )


@database_operation
def delete_chat(user_id):
    if not user_id:
        raise ValueError("A user ID is required.")
    return get_client().table("aichat").delete().eq("user_id", user_id).execute().data
