from __future__ import annotations

from typing import List

from pypdf import PdfReader


def read_pdf_text(pdf_path: str) -> str:
    reader = PdfReader(pdf_path)
    parts: List[str] = []

    for page in reader.pages:
        text = page.extract_text() or ""
        text = text.strip()
        if text:
            parts.append(text)

    return "\n\n".join(parts)


def chunk_text(text: str, chunk_size: int = 900, chunk_overlap: int = 150) -> List[str]:
    if chunk_size <= 0:
        return [text]

    if chunk_overlap >= chunk_size:
        chunk_overlap = 0

    chunks: List[str] = []
    start = 0

    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunk = chunk.strip()
        if chunk:
            chunks.append(chunk)

        start = end - chunk_overlap
        if start < 0:
            start = 0

    return chunks
