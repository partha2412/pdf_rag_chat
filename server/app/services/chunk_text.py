import re

def clean_content(text: str) -> str:
        # Remove layout markers and table wrappers
        text = re.sub(r"-{2,}\s*(?:LEFT|RIGHT)\s*SIDE\s*-{2,}", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"\[/?(?:END\s+)?TABLE(?:\s+\d+)?\]", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"\bRow\s+\d+\s*:\s*\|?", " ", text)
        text = text.replace("|", " ")

        # Optional: strip obvious OCR garbage runs (keeps normal punctuation/currency)
        text = re.sub(r"[~•·▪◦■]+", " ", text)
        text = re.sub(r"(?:\s+[^\w\s₹$.,:/()-]{2,}){2,}", " ", text)

        # Collapse all newlines, tabs, and repeated spaces into single spaces
        text = re.sub(r"\s+", " ", text)
        return text.strip()
    

def create_chunks(
    raw_text: str,
    chunk_size: int = 1200,
    overlap: int = 240,
) -> list[dict]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero.")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size.")

    table_pattern = re.compile(
        r"\[TABLE\s+\d+\].*?\[END TABLE\]",
        flags=re.DOTALL | re.IGNORECASE,
    )
    page_pattern = re.compile(
        r"=====PAGE\s+(\d+)(?:\s*\(Split:\s*\w+\))?====="
    )

    def normalize(text: str) -> str:
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def split_prose(text: str) -> list[str]:
        text = normalize(text)
        if not text:
            return []

        blocks = re.split(r"\n\s*\n", text)
        units = []
        for block in blocks:
            block = block.strip()
            if not block:
                continue
            if len(block) <= chunk_size:
                units.append(block)
                continue

            sentences = re.findall(
                r".*?(?:[.!?](?:\s+|$)|\n+|$)",
                block,
                flags=re.DOTALL,
            )
            sentence_units = [sentence.strip() for sentence in sentences if sentence.strip()]
            units.extend(sentence_units or [block])
        return units

    def make_units(body: str) -> list[str]:
        body = normalize(body)
        if not body:
            return []

        units = []
        position = 0
        for match in table_pattern.finditer(body):
            prose = body[position:match.start()].strip()
            units.extend(split_prose(prose))
            units.append(normalize(match.group(0)))
            position = match.end()

        prose = body[position:].strip()
        units.extend(split_prose(prose))
        return units

    def combine_units(units: list[str]) -> list[str]:
        chunks = []
        current = ""

        for unit in units:
            if not unit:
                continue

            if table_pattern.fullmatch(unit):
                if current:
                    chunks.append(current.strip())
                    current = ""
                chunks.append(unit)
                continue

            if len(unit) > chunk_size:
                if current:
                    chunks.append(current.strip())
                    current = ""
                for start in range(0, len(unit), chunk_size - overlap):
                    part = unit[start:start + chunk_size].strip()
                    if part:
                        chunks.append(part)
                continue

            separator = "\n\n" if current else ""
            candidate = f"{current}{separator}{unit}"
            if len(candidate) <= chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current.strip())
                current = unit

        if current:
            chunks.append(current.strip())

        # Remove exact duplicate chunks caused by repeated extraction regions.
        unique_chunks = []
        seen = set()
        for chunk in chunks:
            cleaned = clean_content(chunk)
            if not cleaned:
                continue
            key = cleaned.lower()
            if key not in seen:
                seen.add(key)
                unique_chunks.append(cleaned)
        return unique_chunks

    all_chunks = []
    parts = page_pattern.split(raw_text)

    for index in range(1, len(parts), 2):
        page_num = int(parts[index])
        body = parts[index + 1]

        page_chunks = combine_units(make_units(body))
        for chunk_idx, content in enumerate(page_chunks, start=1):
            all_chunks.append({
                "chunk_id": f"page_{page_num}_part_{chunk_idx}",
                "page": page_num,
                "part": chunk_idx,
                "content": content,
            })

    return all_chunks
