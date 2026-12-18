import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongo:27017")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "PDF_RAG")

client = AsyncIOMotorClient(MONGO_URI)
db = client[MONGO_DB_NAME]
chat_sessions = db["chat_sessions"]


def create_session_id() -> str:
    """Generates a unique ID for a new chat session."""
    return str(uuid4())


async def create_chat_session(user_id: str) -> str:
    session_id = create_session_id()
    now = datetime.now(timezone.utc)
    await chat_sessions.insert_one({
        "session_id": session_id,
        "user_id": user_id,
        "title": "New chat",
        "created_at": now,
        "updated_at": now,
    })
    return session_id


async def user_owns_chat_session(session_id: str, user_id: str) -> bool:
    return await chat_sessions.find_one(
        {"session_id": session_id, "user_id": user_id},
        {"_id": 1},
    ) is not None


def _get_collection_name(session_id: str) -> str:
    """Sanitizes session_id into a valid MongoDB collection name."""
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", session_id)
    if not safe_id:
        raise ValueError("Invalid session_id provided.")
    return f"chat_{safe_id}"


async def save_message(
    session_id: str,
    role: str,
    content: str,
    sources: Optional[List[Dict[str, Any]]] = None,
) -> None:
    """Inserts a single message into that session's dedicated collection."""
    collection = db[_get_collection_name(session_id)]
    await collection.insert_one({
        "role": role,  # "user" or "assistant"
        "content": content,
        "sources": sources or [],
        "timestamp": datetime.now(timezone.utc),
    })
    updated_at = datetime.now(timezone.utc)
    if role == "user":
        result = await chat_sessions.update_one(
            {"session_id": session_id, "title": "New chat"},
            {"$set": {"title": content[:40], "updated_at": updated_at}},
        )
        if result.matched_count:
            return
    await chat_sessions.update_one(
        {"session_id": session_id},
        {"$set": {"updated_at": updated_at}},
    )


async def get_chat_history(
    session_id: str,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    collection = db[_get_collection_name(session_id)]

    cursor = (
        collection.find({}, {"_id": 0})
        .sort("timestamp", -1)
        .limit(limit)
    )

    messages = await cursor.to_list(length=limit)
    messages.reverse()
    return messages



async def list_chat_sessions(user_id: str) -> List[Dict[str, str]]:
    """Lists only conversations owned by the authenticated user."""
    cursor = chat_sessions.find(
        {"user_id": user_id},
        {"_id": 0, "session_id": 1, "title": 1, "updated_at": 1},
    ).sort("updated_at", -1)
    sessions = await cursor.to_list(length=None)
    return [
        {
            "session_id": session["session_id"],
            "title": session["title"],
            "updated_at": session["updated_at"].isoformat(),
        }
        for session in sessions
    ]


async def delete_chat_session(session_id: str) -> None:
    """Drops the dedicated collection for a chat session."""
    collection = db[_get_collection_name(session_id)]
    await collection.drop()
    await chat_sessions.delete_one({"session_id": session_id})
