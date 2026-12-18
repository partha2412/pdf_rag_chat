from __future__ import annotations

import re
from typing import Any, List, Sequence, Tuple


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]+", text.lower()))


def _extract_source_text(source: Any) -> str:
    if isinstance(source, dict):
        return " ".join(
            str(source.get(k, ""))
            for k in ("title", "content", "text", "snippet", "chunk", "url")
        )
    return " ".join(
        str(getattr(source, k, ""))
        for k in ("title", "content", "text", "snippet", "chunk", "url")
        if hasattr(source, k)
    )


def _rank_sources(query: str, sources: Sequence[Any], top_k: int) -> List[Any]:
    if not sources:
        return []

    query_tokens = _tokenize(query)
    if not query_tokens:
        return list(sources[:top_k])

    scored: List[Tuple[int, int, Any]] = []
    for idx, src in enumerate(sources):
        text_tokens = _tokenize(_extract_source_text(src))
        overlap = len(query_tokens & text_tokens)
        scored.append((-overlap, idx, src))

    scored.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in scored[:top_k]]


def _extract_history_context(past_messages: Sequence[Any], limit: int = 4) -> str:
    if not past_messages:
        return ""

    recent = past_messages[-limit:]
    lines: List[str] = []
    for msg in recent:
        if isinstance(msg, dict):
            role = msg.get("role", "user")
            content = str(msg.get("content", "")).strip()
        else:
            role = getattr(msg, "role", "user")
            content = str(getattr(msg, "content", "")).strip()
        if content:
            lines.append(f"- {role}: {content[:180]}")
    return "\n".join(lines)


def generate_rule_based_answer(
    query: str,
    top_k: int = 5,
    past_messages: Sequence[Any] | None = None,
    sources: Sequence[Any] | None = None,
) -> Tuple[str, List[Any]]:
    """
    Deterministic rule-based fallback for /ask.

    Returns (answer, sources) to match the contract expected by run_in_threadpool.
    """
    cleaned_query = " ".join(query.strip().split())
    ranked_sources = _rank_sources(cleaned_query, sources or [], top_k)

    # 1. Simple intent/keyword rules
    lower_q = cleaned_query.lower()
    if re.fullmatch(r"(hi|hello|hey|yo|good morning|good evening)[!.?]*", lower_q):
        return (
            "Hello. Ask a specific question and I will match it against available context and rules.",
            ranked_sources,
        )

    # 2. Build response from retrieved sources if present
    parts: List[str] = []
    if ranked_sources:
        parts.append(f"Rule-based matches for \"{cleaned_query}\":")
        for i, src in enumerate(ranked_sources, start=1):
            if isinstance(src, dict):
                title = src.get("title") or src.get("source") or f"Source {i}"
                snippet = str(src.get("snippet") or src.get("content") or src.get("text") or "").strip()
            else:
                title = getattr(src, "title", None) or getattr(src, "source", None) or f"Source {i}"
                snippet = str(
                    getattr(src, "snippet", None)
                    or getattr(src, "content", None)
                    or getattr(src, "text", None)
                    or ""
                ).strip()
            snippet = " ".join(snippet.split())[:240]
            parts.append(f"{i}. **{title}**: {snippet}" if snippet else f"{i}. **{title}**")
    else:
        parts.append(
            f"No indexed sources were provided for \"{cleaned_query}\". "
            "Try narrower keywords or switch `method` to `llm` for synthesis."
        )

    # 3. Optional lightweight reference to recent turns
    history_summary = _extract_history_context(past_messages or [])
    if history_summary:
        parts.append(f"\nRecent context:\n{history_summary}")

    return "\n".join(parts), ranked_sources