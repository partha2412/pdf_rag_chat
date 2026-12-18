import os
from typing import Any, Dict, List, Optional, Tuple

import ollama

from app.schemas import SourceChunk
from app.services.prompts import (
    EMPTY_RESPONSE_ANSWER,
    NO_CONTEXT_PLACEHOLDER,
    SYSTEM_PROMPT,
    USER_PROMPT_TEMPLATE,
)
from app.services.vector_db import search_pdf_chunks

# 1. Fixed default host and port for Ollama inside Docker
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://host.docker.internal:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
ollama_client = ollama.Client(host=OLLAMA_HOST)


def generate_answer(
    query: str,
    top_k: int = 5,
    chat_history: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[str, List[SourceChunk]]:
    """Generate an answer using retrieved PDF chunks and the Ollama LLM."""
    search_res = search_pdf_chunks(
        query=query,
        top_k=top_k,
    )

    retrieved = search_res.get("results", [])
    limit = max(1, min(top_k, 20))
    top_results = retrieved[:limit]

    # 2. Safe mapping matching create_chunks fields (page, content, etc.)
    sources = [
        SourceChunk(
            source=item.get("file_name") or item.get("source") or "unknown",
            page=item.get("page"),
            text=item.get("content", ""),
            score=item.get("score"),
        )
        for item in top_results
    ]

    # 3. Fallback if search_pdf_chunks doesn't return a pre-joined "context" string
    context_text = (search_res.get("context") or "").strip()
    if not context_text and top_results:
        context_text = "\n\n".join(
            f"\n{s.text}"
            for s in sources
            if s.text
        )

    messages: List[Dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT}
    ]

    if chat_history:
        for msg in chat_history:
            role = msg.get("role")
            if role in ("user", "assistant"):
                messages.append({
                    "role": role,
                    "content": msg.get("content", ""),
                })

    user_prompt = USER_PROMPT_TEMPLATE.format(
        query=query,
        context_text=context_text if context_text else NO_CONTEXT_PLACEHOLDER,
    )
    messages.append({
        "role": "user",
        "content": user_prompt,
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

    # 4. Works with both ollama dict responses and ChatResponse objects
    if isinstance(response, dict):
        answer = response.get("message", {}).get("content", "").strip()
    else:
        answer = (response.message.content or "").strip()

    return answer or EMPTY_RESPONSE_ANSWER, sources