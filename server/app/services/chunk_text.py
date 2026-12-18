import re

def create_chunks(
    raw_text: str,
    chunk_size: int = 800,
    overlap: int = 150
) -> list[dict]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero.")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size.")

    page_pattern = r"=====PAGE\s+(\d+)(?:\s*\(Split:\s*\w+\))?====="
    parts = re.split(page_pattern, raw_text)

    all_chunks = []

    def word_window_chunks(text: str) -> list[str]:
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if not text:
            return []

        chunks = []
        start = 0
        while start < len(text):
            if len(text) - start <= chunk_size:
                chunks.append(text[start:].strip())
                break

            end = start + chunk_size
            if text[end] not in " \n":
                previous_space = text.rfind(" ", start, end)
                paragraph_break = text.rfind("\n", start, end)
                end = max(previous_space, paragraph_break)
            if end <= start:
                end = start + chunk_size

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)

            overlap_start = max(start, end - overlap)
            if overlap_start > start:
                previous_space = text.find(" ", overlap_start, end)
                if previous_space != -1:
                    overlap_start = previous_space + 1
            start = overlap_start

        return chunks

    for i in range(1, len(parts), 2):
        page_num = int(parts[i])
        body = parts[i + 1]

        clean_body = re.sub(r"--- (?:LEFT|RIGHT) SIDE ---", "", body)
        clean_body = re.sub(r"\n{2,}", "\n", clean_body).strip()

        for chunk_idx, sub_text in enumerate(word_window_chunks(clean_body), start=1):
            if not sub_text:
                continue

            all_chunks.append({
                "chunk_id": f"page_{page_num}_part_{chunk_idx}",
                "page": page_num,
                "part": chunk_idx,
                "content": sub_text
            })

    return all_chunks

# Example usage:
# chunks = chunk_pages_into_subchunks(raw_text, chunk_size=400, overlap=50)
