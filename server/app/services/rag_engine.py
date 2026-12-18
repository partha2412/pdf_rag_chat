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
        if not context_text:
            return FALLBACK_ANSWER, sources

        chunks_by_location: Dict[str, List[Dict[str, Any]]] = {}
        for item in retrieved:
            key = str(item.get("file_name", "Unknown"))
            chunks_by_location.setdefault(key, []).append(item)

        rule_blocks = []
        for file_name in sorted(chunks_by_location):
            file_chunks = chunks_by_location[file_name]
            file_chunks.sort(
                key=lambda item: (
                    item.get("page") if item.get("page") is not None else 0,
                    item.get("part") if item.get("part") is not None else 0,
                )
            )

            previous_text = ""
            previous_location = None
            for item in file_chunks:
                text = str(item.get("content", "")).strip()
                if not text:
                    continue

                normalized = " ".join(text.split())
                location = (item.get("page"), item.get("part"))
                if (
                    previous_location is not None
                    and location[0] == previous_location[0]
                    and normalized == " ".join(previous_text.split())
                ):
                    continue

                if previous_location is not None and location[0] == previous_location[0]:
                    previous_normalized = " ".join(previous_text.split())
                    current_normalized = " ".join(text.split())
                    longest_overlap = min(500, len(previous_normalized), len(current_normalized))
                    overlap_removed = False
                    for length in range(longest_overlap, 30, -1):
                        if previous_normalized.endswith(current_normalized[:length]):
                            text = current_normalized[length:].strip()
                            overlap_removed = bool(text)
                            break
                    if overlap_removed:
                        text = text.strip()
                    elif not text:
                        continue

                page_num = item.get("page")
                page_label = f"Page {page_num}" if page_num is not None else "Page N/A"
                rule_blocks.append(
                    f"[Source: {file_name} | {page_label}]\n{text}"
                )
                previous_text = text
                previous_location = location

        return "\n\n---\n\n".join(rule_blocks) or FALLBACK_ANSWER, sources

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