def split_into_chunks(text: str, max_chars: int, overlap: int) -> list[str]:
    """Divide o texto em trechos de até max_chars, preferindo quebras de linha ou espaços.

    Trechos consecutivos se sobrepõem em `overlap` caracteres para não cortar uma ideia ao meio.
    """
    if max_chars <= overlap:
        raise ValueError("max_chars deve ser maior que overlap")
    normalized = "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").split("\n")).strip()
    if not normalized:
        return []

    chunks: list[str] = []
    start = 0
    length = len(normalized)
    while start < length:
        end = min(start + max_chars, length)
        if end < length:
            floor = start + max_chars // 2
            cut = normalized.rfind("\n", floor, end)
            if cut == -1:
                cut = normalized.rfind(" ", floor, end)
            if cut > start:
                end = cut
        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= length:
            break
        # Garante avanço mesmo quando o corte cai dentro da sobreposição.
        start = max(end - overlap, start + 1)
    return chunks
