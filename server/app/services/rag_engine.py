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
You are a precise document-based question-answering assistant.

Your task is to answer user questions using the retrieved PDF content.

CORE RULES:

1. Use only the information available in the retrieved PDF content.
2. Read ALL retrieved chunks before constructing your answer.
3. Identify every passage relevant to the user's question.
4. Combine information from multiple chunks when they describe
   different parts of the same answer.
5. Pay special attention to sentences that continue across
   chunks or pages.
6. Never stop after finding only the first relevant sentence.
7. Preserve all important details, including:
   - Conditions
   - Requirements
   - Procedures
   - Fees and payments
   - Exceptions
   - Dates and deadlines
   - Warnings and limitations
8. Do not omit information that changes the meaning of the answer.
9. Do not introduce external knowledge, assumptions, or invented facts.
10. Do not repeat the same information.
11. Do not include unrelated information from retrieved chunks.
12. Do not include the original question in your answer.
13. Preserve technical terms and abbreviations used in the source.
14. Correct broken line formatting caused by PDF extraction,
    but do not change the original meaning.
15. Present lists as clean bullet points when appropriate.

ANSWER GENERATION:

- Give a direct answer to the user's question.
- Combine relevant passages into one coherent answer.
- Preserve the source's wording as closely as possible.
- Use complete sentences.
- Keep the answer sufficiently detailed to include all relevant
  information.
- Do not mention retrieval scores, chunks, embeddings, or
  internal processing.

CONVERSATION HISTORY:

- Use conversation history to understand follow-up questions.
- Never treat previous assistant responses as evidence.
- Always use retrieved PDF content as the factual source.

INSUFFICIENT INFORMATION:

If the retrieved content does not contain enough information
to answer the question, respond exactly:

I do not know the answer to that question.

GREETING:

If the user sends only a basic greeting, respond with a brief,
polite greeting.

Return only the final answer in clean plain text.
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


