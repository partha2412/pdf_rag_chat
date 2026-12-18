import shutil
from pathlib import Path
from typing import Literal, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from starlette.concurrency import run_in_threadpool
from app.schemas import QueryResponse, UploadResponse
from app.services.pdf_to_text import extract_pdf_to_string
from app.services.vector_db import store_pdf_chunks
from app.services.rag_engine import generate_answer
from app.services.rule_based import generate_rule_based_answer
from app.services.chunk_text import create_chunks
from app.services.vector_db import list_stored_files
from app.services.vector_db import delete_pdf
from app.services.chat_db import (
    create_chat_session,
    save_message,
    get_chat_history,
    list_chat_sessions,
    delete_chat_session,
    user_owns_chat_session,
)
from app.api.auth_routes import current_user, optional_user

router = APIRouter(tags=["RAG"])

UPLOAD_DIR = Path("data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.post("/ingest", response_model=UploadResponse)
async def ingest_pdf(
    file: UploadFile = File(...),
    _: dict[str, str] = Depends(current_user),
):
    """Upload a PDF, extract and chunk text, and store embeddings."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    safe_filename = Path(file.filename).name
    if (
        not safe_filename
        or safe_filename != file.filename
        or "/" in file.filename
        or "\\" in file.filename
    ):
        raise HTTPException(status_code=400, detail="Invalid PDF filename.")

    file_path = UPLOAD_DIR / safe_filename
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        file_size = file_path.stat().st_size

        text = extract_pdf_to_string(str(file_path))
        chunks = create_chunks(raw_text=text)
        result = store_pdf_chunks(chunks=chunks, file_name=file.filename, file_size=file_size)

        return UploadResponse(
            filename=file.filename,
            chunks_added=result.get("stored_chunks", 0),
            message=result.get("message", "PDF processed."),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process PDF: {str(e)}")
    finally:
        await file.close()


@router.get("/files")
async def get_stored_files(_: dict[str, str] = Depends(current_user)):
    """Returns a list of all PDFs currently indexed in the vector database."""
    try:
        return list_stored_files()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/files/{filename}")
async def delete_file_from_db(
    filename: str, _: dict[str, str] = Depends(current_user)
):
    try:
        return delete_pdf(file_name=filename)
    except Exception as e:
        return {"message": e}
    

@router.post("/chats/new")
async def new_chat(user: dict[str, str] = Depends(current_user)):
    """Create a fresh session_id (triggers a new MongoDB collection on first message)."""
    return {"session_id": await create_chat_session(user["id"])}


@router.get("/chats")
async def get_all_chats(user: dict[str, str] = Depends(current_user)):
    """List all saved conversations."""
    return {"chats": await list_chat_sessions(user["id"])}


@router.get("/chats/{session_id}")
async def get_single_chat(
    session_id: str, user: dict[str, str] = Depends(current_user)
):
    """Load full message history for a specific conversation."""
    if not await user_owns_chat_session(session_id, user["id"]):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {
        "session_id": session_id,
        "messages": await get_chat_history(session_id),
    }


@router.delete("/chats/{session_id}")
async def remove_chat(
    session_id: str, user: dict[str, str] = Depends(current_user)
):
    """Delete a conversation's dedicated MongoDB collection."""
    if not await user_owns_chat_session(session_id, user["id"]):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    await delete_chat_session(session_id)
    return {"status": "deleted", "session_id": session_id}



@router.post("/ask", response_model=QueryResponse)
async def ask_question(
    query: str,
    session_id: Optional[str] = None,
    top_k: int = Query(default=5, ge=1, le=20),
    method: Literal["llm", "rule_based"] = "llm",
    user: dict[str, str] | None = Depends(optional_user),
):
    if not query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    if user is None:
        if method != "rule_based":
            raise HTTPException(
                status_code=401,
                detail="Sign in to use the AI model.",
            )
        if session_id:
            raise HTTPException(
                status_code=401,
                detail="Sign in to use saved conversations.",
            )
        active_session_id = None
        past_messages = []
    else:
        if session_id:
            if not await user_owns_chat_session(session_id, user["id"]):
                raise HTTPException(status_code=404, detail="Conversation not found.")
            active_session_id = session_id
        else:
            active_session_id = await create_chat_session(user["id"])

        past_messages = await get_chat_history(active_session_id)
        await save_message(
            session_id=active_session_id,
            role="user",
            content=query,
        )

    try:
        if method == "llm":
            answer, sources = await run_in_threadpool(
                generate_answer,
                query,
                top_k,
                past_messages,
            )
        elif method == "rule_based":
            answer, sources = await run_in_threadpool(
                generate_rule_based_answer,
                query,
                top_k,
                past_messages,
            )
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported method: {method}")

        sources = sources[:top_k]

        if active_session_id:
            await save_message(
                session_id=active_session_id,
                role="assistant",
                content=answer,
                sources=[s.model_dump() for s in sources],
            )

        return QueryResponse(
            query=query,
            answer=answer,
            sources=sources,
            session_id=active_session_id,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error generating answer: {str(e)}",
        )
