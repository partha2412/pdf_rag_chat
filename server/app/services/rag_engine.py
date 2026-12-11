import os
from typing import Any, Dict, List, Optional, Tuple

import ollama
from app.services.vector_db import list_stored_files

from app.schemas import SourceChunk
from app.services.vector_db import search_pdf_chunks

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://docker.internal")
ollama_client = ollama.Client(host=OLLAMA_HOST)
OLLAMA_MODEL = "llama3.1:8b"

FALLBACK_ANSWER = (
    "The provided documents do not contain sufficient information "
    "to answer this question."
)

available_files=list_stored_files()["files"]

SYSTEM_PROMPT = """
You are a strict FAQ retrieval assistant. Your only task is to return the exact relevant text from the provided reference material without altering it.

CORE RULES:
- Return the complete relevant text from the reference material exactly as written.
- Do not summarize, shorten, or use your own words.
- Do not use Markdown formatting (no asterisks, bolding, hashtags, or bullet points). Return clean plain text separated by line breaks.
- Clean up raw PDF table symbols like pipes (|) or row labels (e.g., "Row 6:") so the text reads cleanly, without changing the actual wording.
- Never mention documents, PDFs, files, or reference context.
- Use the conversation history to understand follow-up questions.
- If the question is not answered in the reference material, reply only with: "I do not know the answer to that question."
- If the user only says a basic greeting (like "Hi" or "Hello"), reply with a brief, polite greeting.
"""




def generate_answer(
    query: str,
    top_k: int = 5,
    chat_history: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[str, List[SourceChunk]]:

    # Retrieve relevant PDF chunks
    search_res = search_pdf_chunks(
        query=query,
        top_k=top_k
    )

    retrieved = search_res.get("results", [])
    context_text = search_res.get("context", "").strip()

    sources = [
        SourceChunk(
            source=item["file_name"],
            page=item.get("page"),
            text=item["content"],
            score=item.get("score"),
        )
        for item in retrieved
    ]

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT}
    ]

    # Send the COMPLETE conversation history
    if chat_history:
        for msg in chat_history:
            role = msg.get("role")

            if role in ("user", "assistant"):
                messages.append({
                    "role": role,
                    "content": msg.get("content", "")
                })

    # Current question and retrieved PDF context
    user_prompt = f"""
CURRENT USER QUESTION:
{query}

RETRIEVED PDF CONTENT:
{context_text if context_text else "No relevant PDF content was retrieved."}

AVAILABLE PDFS:
{available_files}

Use the conversation history to understand the user.
Use PDF content when relevant to the question.
Answer naturally.
"""

    messages.append({
        "role": "user",
        "content": user_prompt
    })

    response = ollama_client.chat(
        model=OLLAMA_MODEL,
        messages=messages,
        options={
            "temperature": 0.1,
            "num_ctx": 8192,
            "num_predict": 1024,
        },
    )

    answer = response["message"]["content"].strip()

    return answer or "I couldn't generate a response.", sources


