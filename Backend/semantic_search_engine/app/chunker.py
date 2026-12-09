def chunk_text(text, chunk_size=200, chunk_overlap=50):
    """Split text into deterministic overlapping character chunks.

    Prefer a nearby paragraph, line, sentence, or word boundary while keeping
    the configured maximum size. This small local implementation avoids
    importing the larger LangChain stack in ingestion and API startup paths.
    """
    if chunk_size < 1 or not 0 <= chunk_overlap < chunk_size:
        raise ValueError("chunk_size must be positive and overlap must be smaller than chunk_size")
    text = text.strip()
    if not text:
        return []

    separators = ("\n\n", "\n", ". ", " ")
    chunks = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        if end < len(text):
            floor = start + max(1, chunk_size // 2)
            candidates = [text.rfind(separator, floor, end) for separator in separators]
            boundary = max(candidates)
            if boundary >= floor:
                end = boundary + (2 if text[boundary:boundary + 2] == ". " else 0)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(start + 1, end - chunk_overlap)
        while start < len(text) and text[start].isspace():
            start += 1
    return chunks
