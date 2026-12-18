from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Dict, List, Sequence, Tuple

from app.schemas import SourceChunk
from app.services.vector_db import search_pdf_chunks

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in",
    "is", "it", "of", "on", "or", "the", "to", "what", "which", "who", "how",
}

_QA_SPLIT_RE = re.compile(r"(?=\bQ\.\s*)", re.IGNORECASE)
_ANS_SPLIT_RE = re.compile(r"\bAns\.\s*", re.IGNORECASE)


def _normalize_text(text: str) -> str:
    text = re.sub(r"---\s*(LEFT|RIGHT)\s*SIDE\s*---", " ", text)
    text = re.sub(r"\[/?TABLE[^\]]*\]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _tokens(text: str) -> List[str]:
    raw = re.findall(r"[a-z0-9]+", text.lower())
    out: List[str] = []
    for tok in raw:
        if tok in _STOPWORDS or len(tok) <= 1:
            continue
        # Lightweight stemming for plurals / verb forms
        if len(tok) > 4 and tok.endswith("ies"):
            tok = tok[:-3] + "y"
        elif len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
            tok = tok[:-1]
        out.append(tok)
    return out


def _source_text(src: Any) -> str:
    if isinstance(src, dict):
        return str(src.get("text") or src.get("content") or src.get("snippet") or "")
    return str(getattr(src, "text", None) or getattr(src, "content", None) or "")


def _source_meta(src: Any, idx: int) -> Tuple[str, Any, str, Any]:
    if isinstance(src, dict):
        name = src.get("source") or src.get("file_name") or src.get("title") or f"Source {idx}"
        page = src.get("page")
        text = _source_text(src)
        score = src.get("score")
        return name, page, text, score
    return (
        getattr(src, "source", None) or f"Source {idx}",
        getattr(src, "page", None),
        _source_text(src),
        getattr(src, "score", None),
    )


def _is_noisy_table(text: str) -> bool:
    return text.lstrip().startswith("[TABLE") and "Row 1:" in text and "Q." not in text


def _extract_best_qa_answer(query: str, text: str) -> str:
    q_terms = set(_tokens(query))
    blocks = _QA_SPLIT_RE.split(text)

    best_ans = ""
    best_overlap = -1

    for block in blocks:
        parts = _ANS_SPLIT_RE.split(block, maxsplit=1)
        if len(parts) != 2:
            continue
        question_part, answer_part = parts
        q_overlap = len(q_terms & set(_tokens(question_part)))
        if q_overlap > best_overlap:
            best_overlap = q_overlap
            best_ans = _normalize_text(answer_part)

    if best_ans and best_overlap >= 1:
        return best_ans

    cleaned = _normalize_text(text)
    return cleaned[:450]


def _score_chunks(query: str, sources: Sequence[Any]) -> List[Tuple[float, int, Any]]:
    q_tokens = _tokens(query)
    q_set = set(q_tokens)
    n_docs = max(len(sources), 1)

    doc_tokens_list: List[List[str]] = []
    df: Counter[str] = Counter()
    for src in sources:
        _, _, text, _ = _source_meta(src, 0)
        toks = _tokens(_normalize_text(text))
        doc_tokens_list.append(toks)
        df.update(set(toks))

    scored: List[Tuple[float, int, Any]] = []
    for idx, (src, toks) in enumerate(zip(sources, doc_tokens_list)):
        name, _, raw_text, vec_score = _source_meta(src, idx)
        tf = Counter(toks)

        tfidf = 0.0
        for term in q_set:
            if tf[term]:
                idf = math.log((n_docs + 1) / (df[term] + 1)) + 1.0
                tfidf += (1.0 + math.log(tf[term])) * idf

        # Boost explicit Q&A matches and vector score; penalize OCR tables & TOC
        qa_bonus = 2.5 if re.search(r"\bQ\.\s*", raw_text) and "Ans." in raw_text else 0.0
        table_penalty = -4.0 if _is_noisy_table(raw_text) else 0.0
        toc_penalty = -2.0 if "Contents:" in raw_text else 0.0
        vec_bonus = float(vec_score) * 2.0 if isinstance(vec_score, (int, float)) else 0.0

        total = tfidf + qa_bonus + vec_bonus + table_penalty + toc_penalty
        scored.append((total, idx, src))

    scored.sort(key=lambda item: (-item[0], item[1]))
    return scored


def generate_rule_based_answer(
    query: str,
    top_k: int = 5,
    past_messages: Sequence[Any] | None = None,
    sources: Sequence[Any] | None = None,
) -> Tuple[str, List[SourceChunk]]:
    cleaned_query = " ".join(query.strip().split())

    if sources is None:
        fetch_k = max(top_k * 4, 20)
        search_result = search_pdf_chunks(query=cleaned_query, top_k=fetch_k)
        raw_items = search_result.get("results", [])
        sources = [
            SourceChunk(
                source=item["file_name"],
                page=item.get("page"),
                text=item["content"],
                score=item.get("score"),
            )
            for item in raw_items
        ]

    scored = _score_chunks(cleaned_query, sources)
    ranked_sources: List[SourceChunk] = []
    for _, idx, src in scored[:top_k]:
        name, page, text, score = _source_meta(src, idx)
        ranked_sources.append(
            src
            if isinstance(src, SourceChunk)
            else SourceChunk(source=name, page=page, text=text, score=score)
        )

    lower_q = cleaned_query.lower()
    if re.fullmatch(r"(hi|hello|hey|yo|good morning|good evening)[!.?]*", lower_q):
        return (
            "Hello. Ask a specific question and I will match it against indexed document rules.",
            ranked_sources,
        )

    if not ranked_sources:
        return (
            f'No indexed sources were found for "{cleaned_query}".',
            [],
        )

    top_text = ranked_sources[0].text or ""
    extracted_answer = _extract_best_qa_answer(cleaned_query, top_text)

    lines = [extracted_answer, "", "Sources:"]
    for i, src in enumerate(ranked_sources, start=1):
        page_str = f" (p. {src.page})" if src.page is not None else ""
        snippet = _normalize_text(src.text or "")[:160]
        lines.append(f"{i}. **{src.source}**{page_str}: {snippet}")

    return extracted_answer, ranked_sources