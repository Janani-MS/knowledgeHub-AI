def chunk_text(
    text: str, chunk_size: int = 1000, overlap: int = 200
) -> list[dict[str, int | str]]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive.")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size.")
    if not text.strip():
        return []

    chunks: list[dict[str, int | str]] = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append({"chunk_index": len(chunks), "text": text[start:end]})
        if end >= len(text):
            break
        start += chunk_size - overlap

    return chunks
