from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, List, Optional, Sequence, Tuple

from app.schemas import SourceChunk
from app.services.vector_db import search_pdf_chunks

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in",
    "is", "it", "of", "on", "or", "the", "to", "what", "which", "who", "how",
}

_QA_SPLIT_RE = re.compile(r"(?=\bQ\.\s*)", re.IGNORECASE)
# Match "Ans." or "Ans:" (with optional spaces)
_ANS_SPLIT_RE = re.compile(r"\bAns\s*[.]\s*", re.IGNORECASE)
_NEXT_Q_RE = re.compile(r"\bQ\.\s*", re.IGNORECASE)
_CHUNK_ID_RE = re.compile(r"page_(\d+)_part_(\d+)")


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


def _source_chunk_id(src: Any) -> Optional[str]:
    if isinstance(src, dict):
        cid = src.get("chunk_id")
        return str(cid) if cid else None
    cid = getattr(src, "chunk_id", None)
    return str(cid) if cid else None


def _source_meta(src: Any, idx: int) -> Tuple[str, Any, str, Any, Optional[str]]:
    if isinstance(src, dict):
        name = src.get("source") or src.get("file_name") or src.get("title") or f"Source {idx}"
        page = src.get("page")
        text = _source_text(src)
        score = src.get("score")
        return name, page, text, score, _source_chunk_id(src)
    return (
        getattr(src, "source", None) or f"Source {idx}",
        getattr(src, "page", None),
        _source_text(src),
        getattr(src, "score", None),
        _source_chunk_id(src),
    )


def _chunk_key_from_id(chunk_id: Optional[str], page: Any) -> Tuple[int, int]:
    if chunk_id:
        m = _CHUNK_ID_RE.search(chunk_id)
        if m:
            return int(m.group(1)), int(m.group(2))
    return (int(page) if isinstance(page, int) else 9999, 0)


def _is_noisy_table(text: str) -> bool:
    return text.lstrip().startswith("[TABLE") and "Row 1:" in text and "Q." not in text


def _is_empty_or_header_only(text: str) -> bool:
    stripped = re.sub(r"---\s*(LEFT|RIGHT)\s*SIDE\s*---", "", text).strip()
    return len(re.findall(r"[A-Za-z0-9]", stripped)) < 15


def _build_sequential_map(
    sources: Sequence[Any],
) -> Tuple[List[Tuple[Tuple[int, int], str]], dict[Tuple[int, int], int]]:
    """Build sorted (page, part) -> text sequence for exact neighbor stitching."""
    by_key: dict[Tuple[int, int], str] = {}
    for idx, src in enumerate(sources):
        _, page, text, _, cid = _source_meta(src, idx)
        key = _chunk_key_from_id(cid, page)
        if key not in by_key or len(text) > len(by_key[key]):
            by_key[key] = text

    ordered = sorted(by_key.items(), key=lambda item: item[0])
    pos = {key: i for i, (key, _) in enumerate(ordered)}
    return ordered, pos


def _clean_answer_tail(text: str) -> str:
    cleaned = _normalize_text(text)
    cleaned = re.sub(r"(?<=[.!?])\s+\d+\s*$", "", cleaned)
    cleaned = re.sub(r"\s+\d+\s+(?=[A-Z])", " ", cleaned).strip()
    return cleaned


def _extract_best_qa_answer(
    query: str,
    best_src: Any,
    all_sources: Sequence[Any],
) -> str:
    q_terms = set(_tokens(query))
    _, best_page, best_text, _, best_cid = _source_meta(best_src, 0)
    best_key = _chunk_key_from_id(best_cid, best_page)

    ordered, pos = _build_sequential_map(all_sources)
    start_idx = pos.get(best_key, -1)

    blocks = _QA_SPLIT_RE.split(best_text)
    best_ans = ""
    best_overlap = -1
    best_block_idx = -1
    needs_next_chunk_ans = False

    for i, block in enumerate(blocks):
        parts = _ANS_SPLIT_RE.split(block, maxsplit=1)
        if len(parts) == 2:
            question_part, answer_part = parts
            q_overlap = len(q_terms & set(_tokens(question_part)))
            if q_overlap > best_overlap:
                best_overlap = q_overlap
                best_ans = answer_part.strip()
                best_block_idx = i
                # If nothing follows "Ans." in this chunk, the answer begins at the start of the next chunk
                needs_next_chunk_ans = not bool(best_ans)
        elif i == len(blocks) - 1 and re.search(r"\bQ\.\s*", block, re.IGNORECASE):
            # Question itself ends at the chunk boundary (no "Ans." yet)
            q_overlap = len(q_terms & set(_tokens(block)))
            if q_overlap > best_overlap:
                best_overlap = q_overlap
                best_ans = ""
                best_block_idx = i
                needs_next_chunk_ans = True

    if best_overlap < 1 or (not best_ans and not needs_next_chunk_ans):
        cleaned = _normalize_text(best_text)
        return re.sub(r"\s+\d+\s*$", "", cleaned)[:450]

    # Stitch from the next sequential chunk(s) whenever the answer starts or continues there
    if start_idx != -1 and (needs_next_chunk_ans or best_block_idx == len(blocks) - 1):
        for _, nxt_text in ordered[start_idx + 1 :]:
            if _is_empty_or_header_only(nxt_text) or _is_noisy_table(nxt_text):
                continue
            nxt_clean = re.sub(r"---\s*(LEFT|RIGHT)\s*SIDE\s*---", " ", nxt_text)

            # Stop at the next question in the continuation chunk
            q_match = _NEXT_Q_RE.search(nxt_clean)
            segment = nxt_clean[: q_match.start()] if q_match else nxt_clean

            # Only strip a leading "Ans." / "Ans:" if the previous chunk didn't already have it
            if needs_next_chunk_ans and not best_ans:
                ans_match = _ANS_SPLIT_RE.search(segment)
                if ans_match:
                    segment = segment[ans_match.end() :]
                needs_next_chunk_ans = False

            best_ans = (best_ans + " " + segment).strip()
            if q_match:
                break

    return _clean_answer_tail(best_ans)


def _score_chunks(query: str, sources: Sequence[Any]) -> List[Tuple[float, int, Any]]:
    q_tokens = _tokens(query)
    q_set = set(q_tokens)
    n_docs = max(len(sources), 1)

    doc_tokens_list: List[List[str]] = []
    df: Counter[str] = Counter()
    for idx, src in enumerate(sources):
        _, _, text, _, _ = _source_meta(src, idx)
        toks = _tokens(_normalize_text(text))
        doc_tokens_list.append(toks)
        df.update(set(toks))

    scored: List[Tuple[float, int, Any]] = []
    for idx, (src, toks) in enumerate(zip(sources, doc_tokens_list)):
        _, _, raw_text, vec_score, _ = _source_meta(src, idx)
        tf = Counter(toks)

        tfidf = 0.0
        for term in q_set:
            if tf[term]:
                idf = math.log((n_docs + 1) / (df[term] + 1)) + 1.0
                tfidf += (1.0 + math.log(tf[term])) * idf

        has_qa = bool(re.search(r"\bQ\.\s*", raw_text) and _ANS_SPLIT_RE.search(raw_text))
        qa_bonus = 2.5 if has_qa else 0.0
        empty_penalty = -10.0 if _is_empty_or_header_only(raw_text) else 0.0
        table_penalty = -5.0 if _is_noisy_table(raw_text) else 0.0
        toc_penalty = -3.0 if "Contents:" in raw_text else 0.0
        vec_bonus = float(vec_score) * 2.0 if isinstance(vec_score, (int, float)) else 0.0

        total = tfidf + qa_bonus + vec_bonus + empty_penalty + table_penalty + toc_penalty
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
        fetch_k = max(top_k * 5, 25)
        search_result = search_pdf_chunks(query=cleaned_query, top_k=fetch_k)
        raw_items = search_result.get("results", [])
        sources = [
            {
                "chunk_id": item.get("chunk_id"),
                "source": item["file_name"],
                "page": item.get("page"),
                "text": item["content"],
                "score": item.get("score"),
            }
            for item in raw_items
        ]

    scored = _score_chunks(cleaned_query, sources)
    ranked_sources: List[SourceChunk] = []
    for _, idx, src in scored[:top_k]:
        name, page, text, score, _ = _source_meta(src, idx)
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

    top_src = scored[0][2]
    extracted_answer = _extract_best_qa_answer(cleaned_query, top_src, sources)
    return extracted_answer, ranked_sources