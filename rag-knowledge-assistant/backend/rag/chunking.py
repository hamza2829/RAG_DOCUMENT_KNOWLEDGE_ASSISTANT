from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List


@dataclass(frozen=True)
class Chunk:
    chunk_index: int
    text: str


def _normalize_whitespace(text: str) -> str:
    return " ".join(text.replace("\u00a0", " ").split())


def chunk_text(
    text: str,
    *,
    chunk_size_words: int = 800,
    overlap_words: int = 150,
    min_chunk_words: int = 80,
) -> List[Chunk]:
    text = _normalize_whitespace(text)
    if not text:
        return []

    words = text.split(" ")
    if len(words) < min_chunk_words:
        return []

    chunks: list[Chunk] = []
    step = max(1, chunk_size_words - overlap_words)

    idx = 0
    chunk_index = 0
    while idx < len(words):
        window = words[idx : idx + chunk_size_words]
        if len(window) < min_chunk_words:
            break

        chunk_text_val = " ".join(window).strip()
        if chunk_text_val:
            chunks.append(Chunk(chunk_index=chunk_index, text=chunk_text_val))
            chunk_index += 1

        idx += step

    return chunks
