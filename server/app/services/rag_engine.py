import os
from typing import Any, Dict, List, Literal, Optional, Tuple

import ollama

from app.services.prompts import (
    EMPTY_RESPONSE_ANSWER,
    FALLBACK_ANSWER,
    NO_CONTEXT_PLACEHOLDER,
    SYSTEM_PROMPT,
    USER_PROMPT_TEMPLATE,
)
from app.schemas import SourceChunk
from app.services.vector_db import list_stored_files, search_pdf_chunks

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://docker.internal")
ollama_client = ollama.Client(host=OLLAMA_HOST)
OLLAMA_MODEL = "llama3.1:8b"

available_files = list_stored_files()["files"]


def generate_answer(
    query: str,
    top_k: int = 5,
    chat_history: Optional[List[Dict[str, Any]]] = None,
    method: Literal["llm", "rule_based"] = "llm",
) -> Tuple[str, List[SourceChunk]]:
    # Retrieve relevant PDF chunks
    search_res = search_pdf_chunks(
        query=query,
        top_k=top_k,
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

    if method == "rule_based":
        return context_text or FALLBACK_ANSWER, sources

    messages: List[Dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT}
    ]

    # Send the COMPLETE conversation history
    if chat_history:
        for msg in chat_history:
            role = msg.get("role")
            if role in ("user", "assistant"):
                messages.append({
                    "role": role,
                    "content": msg.get("content", ""),
                })

    # Current question and retrieved PDF context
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

    answer = response["message"]["content"].strip()

    return answer or EMPTY_RESPONSE_ANSWER, sources