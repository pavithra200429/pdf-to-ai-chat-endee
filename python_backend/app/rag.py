from __future__ import annotations

from typing import List, Dict

from .config import settings


def build_rag_prompt(question: str, contexts: List[str]) -> str:
    context_block = "\n\n---\n\n".join(contexts)

    return (
        "You are a helpful assistant. Answer the question using ONLY the context below. "
        "If the context does not contain the answer, say you don't know.\n\n"
        f"Context:\n{context_block}\n\n"
        f"Question: {question}\n"
        "Answer:"
    )


def answer_with_openai(question: str, contexts: List[str]) -> str:
    if not settings.openai_api_key:
        return (
            "OPENAI_API_KEY is not set. I can retrieve relevant chunks, but I cannot generate an AI answer. "
            "Please set OPENAI_API_KEY in your environment and try again."
        )

    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    prompt = build_rag_prompt(question, contexts)

    resp = client.chat.completions.create(
        model=settings.openai_chat_model,
        messages=[
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )

    return resp.choices[0].message.content or ""


def make_sources(results: List[Dict]) -> List[Dict]:
    sources: List[Dict] = []
    for r in results:
        sources.append(
            {
                "id": r.get("id", ""),
                "similarity": r.get("similarity", 0.0),
                "text_preview": (r.get("meta_text", "")[:240] + "...") if r.get("meta_text", "") else "",
            }
        )
    return sources
