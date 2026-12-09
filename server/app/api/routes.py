import shutil
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, UploadFile, File, HTTPException

from app.schemas import QueryResponse, UploadResponse
from app.services.pdf_to_text import extract_pdf_to_string
from app.services.vector_db import store_pdf_chunks
from app.services.rag_engine import generate_answer
from app.services.chunk_text import create_chunks
from app.services.chat_db import (
    create_session_id,
    save_message,
    get_chat_history,
    list_chat_sessions,
    delete_chat_session,
)

router = APIRouter(tags=["RAG"])

UPLOAD_DIR = Path("data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.post("/ingest", response_model=UploadResponse)
async def ingest_pdf(file: UploadFile = File(...)):
    """Upload a PDF, extract and chunk text, and store embeddings."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    file_path = UPLOAD_DIR / file.filename

    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        text = extract_pdf_to_string(str(file_path))
        chunks = create_chunks(raw_text=text)
        result = store_pdf_chunks(chunks=chunks, file_name=file.filename)

        return UploadResponse(
            filename=file.filename,
            chunks_added=result.get("stored_chunks", 0),
            message=result.get("message", "PDF processed."),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process PDF: {str(e)}")
    finally:
        await file.close()


@router.post("/chats/new")
async def new_chat():
    """Create a fresh session_id (triggers a new MongoDB collection on first message)."""
    return {"session_id": create_session_id()}


@router.get("/chats")
async def get_all_chats():
    """List all saved conversations."""
    return {"chats": await list_chat_sessions()}


@router.get("/chats/{session_id}")
async def get_single_chat(session_id: str):
    """Load full message history for a specific conversation."""
    return {
        "session_id": session_id,
        "messages": await get_chat_history(session_id),
    }


@router.delete("/chats/{session_id}")
async def remove_chat(session_id: str):
    """Delete a conversation's dedicated MongoDB collection."""
    await delete_chat_session(session_id)
    return {"status": "deleted", "session_id": session_id}


@router.post("/ask", response_model=QueryResponse)
async def ask_question(
    query: str,
    session_id: Optional[str] = None,
    top_k: int = 5,
):
    """Query ingested PDFs using conversation memory and store the turn in MongoDB."""
    if not query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    active_session_id = session_id or create_session_id()

    try:
        # 1. Fetch prior messages from this chat's MongoDB collection
        past_messages = await get_chat_history(active_session_id, limit=10)

        # 2. Generate answer grounded in PDF chunks + chat history
        answer, sources = generate_answer(
            query=query,
            top_k=top_k,
            chat_history=past_messages,
        )

        # 3. Save both user and assistant messages to this chat's MongoDB collection
        await save_message(
            session_id=active_session_id,
            role="user",
            content=query,
        )
        await save_message(
            session_id=active_session_id,
            role="assistant",
            content=answer,
            sources=[s.model_dump() for s in sources],
        )

        # Note: If your QueryResponse schema in app/schemas.py allows extra fields
        # or has `session_id: Optional[str] = None`, include session_id in the return:
        return QueryResponse(
            query=query,
            answer=answer,
            sources=sources,
            session_id=active_session_id,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating answer: {str(e)}")
