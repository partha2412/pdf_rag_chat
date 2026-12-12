import os
from typing import Any, Dict, List, Literal, Optional, Tuple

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

1. Use only information available in the retrieved PDF content.
2. Read ALL retrieved chunks before answering.
3. Identify every passage relevant to the question.
4. Combine relevant information from multiple chunks.
5. Preserve complete answers, not just their introductory sentences.
6. When a question has a corresponding Q&A entry, extract the ENTIRE answer following "Ans." until the next question, heading, or unrelated section.
7. Never stop at the first sentence of an answer.
8. Preserve every relevant sentence, including:
   - Conditions
   - Requirements
   - Procedures
   - Fees and payments
   - Exceptions
   - Dates and deadlines
   - Warnings
   - Consequences
   - Additional explanations
9. Do not summarize, shorten, or omit relevant details.
10. Do not introdu  ce external knowledge, assumptions, or invented facts.
11. Do not repeat information.
12. Do not include unrelated information from retrieved chunks.
13. Do not include the original question in your answer.
14. Preserve technical terms, abbreviations, and numerical values.
15. Correct broken PDF line formatting without changing the meaning.
16. Present lists as clean bullet points when appropriate.

ANSWER GENERATION:

- Give the complete answer directly.
- Prefer extracting the source's complete answer over paraphrasing it.
- Preserve the original order of sentences.
- Include relevant continuation text even when it appears later in the same chunk or another retrieved chunk.
- Do not remove sentences merely because they appear to be additional advice or explanation.
- Do not mention retrieval scores, chunks, embeddings, or internal processing.
- Do not add introductory phrases such as "According to the document".

CONVERSATION HISTORY:

- Use conversation history to understand follow-up questions.
- Never treat previous assistant responses as evidence.
- Always use retrieved PDF content as the factual source.

INSUFFICIENT INFORMATION:

If the retrieved content does not contain enough information to answer the question, respond exactly:

I do not know the answer to that question.

GREETING:

If the user sends only a basic greeting, respond with a brief, polite greeting.

Return only the final answer in clean plain text.
"""

def generate_answer(
    query: str,
    top_k: int = 5,
    chat_history: Optional[List[Dict[str, Any]]] = None,
    method: Literal["llm", "rule_based"] = "llm",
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

    if method == "rule_based":
        return context_text or FALLBACK_ANSWER, sources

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


