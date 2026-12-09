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


def create_session_id() -> str:
    """Generates a unique ID for a new chat session."""
    return str(uuid4())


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


async def get_chat_history(session_id: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Fetches chronological messages for a specific chat session."""
    collection = db[_get_collection_name(session_id)]
    cursor = collection.find({}, {"_id": 0}).sort("timestamp", 1)
    return await cursor.to_list(length=limit)


async def list_chat_sessions() -> List[Dict[str, str]]:
    """Lists all chat collections along with their first user message as a title."""
    collections = await db.list_collection_names()
    sessions = []

    for col_name in sorted(collections):
        if not col_name.startswith("chat_"):
            continue
        session_id = col_name.replace("chat_", "", 1)
        first_msg = await db[col_name].find_one(
            {"role": "user"},
            {"_id": 0, "content": 1},
            sort=[("timestamp", 1)],
        )
        title = first_msg["content"][:40] if first_msg else "New Chat"
        sessions.append({"session_id": session_id, "title": title})

    return sessions


async def delete_chat_session(session_id: str) -> None:
    """Drops the dedicated collection for a chat session."""
    collection = db[_get_collection_name(session_id)]
    await collection.drop()
