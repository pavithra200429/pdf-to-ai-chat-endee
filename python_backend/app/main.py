from __future__ import annotations

import os
import tempfile
import uuid
from typing import List

from fastapi import FastAPI, File, UploadFile, HTTPException
from pydantic import BaseModel

from .config import settings
from .endee_client import EndeeClient
from .embeddings import embed_text, embed_texts
from .pdf_utils import read_pdf_text, chunk_text
from .rag import answer_with_openai, make_sources


app = FastAPI(title="PDF to AI Chat (Endee)")


class UploadResponse(BaseModel):
    pdf_id: str
    chunks_indexed: int


class IndexFromUrlRequest(BaseModel):
    doc_id: str
    download_url: str


class DeletePdfRequest(BaseModel):
    doc_id: str


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5
    pdf_id: str | None = None


class SearchResponse(BaseModel):
    query: str
    results: List[dict]


class ChatRequest(BaseModel):
    query: str
    top_k: int = 5
    pdf_id: str | None = None


class ChatResponse(BaseModel):
    query: str
    answer: str
    sources: List[dict]


def get_endee() -> EndeeClient:
    return EndeeClient()


def ensure_index(client: EndeeClient) -> None:
    client.create_index_if_needed(
        index_name=settings.endee_index_name,
        dim=settings.endee_vector_dim,
        space_type=settings.endee_space_type,
    )


@app.get("/health")
def health() -> dict:
    client = get_endee()
    ok = client.health()
    return {"status": "ok", "endee": ok}


@app.post("/upload_pdf", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...)) -> UploadResponse:
    client = get_endee()
    ensure_index(client)

    pdf_id = str(uuid.uuid4())

    suffix = os.path.splitext(file.filename or "file.pdf")[1]
    if suffix.lower() != ".pdf":
        suffix = ".pdf"

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        contents = await file.read()
        tmp.write(contents)
        tmp_path = tmp.name

    try:
        text = read_pdf_text(tmp_path)
        chunks = chunk_text(text, chunk_size=900, chunk_overlap=150)

        if not chunks:
            return UploadResponse(pdf_id=pdf_id, chunks_indexed=0)

        vectors = embed_texts(chunks)

        payload = []
        for i, (chunk, vec) in enumerate(zip(chunks, vectors)):
            vector_id = f"{pdf_id}-{i}"
            payload.append(
                {
                    "id": vector_id,
                    "vector": vec,
                    "meta": chunk,
                    "filter": "{\"pdf_id\": \"" + pdf_id + "\"}",
                }
            )

        client.insert_vectors(settings.endee_index_name, payload)
        return UploadResponse(pdf_id=pdf_id, chunks_indexed=len(chunks))

    finally:
        try:
            os.remove(tmp_path)
        except Exception:
            pass


@app.post("/index_from_url", response_model=UploadResponse)
def index_from_url(req: IndexFromUrlRequest) -> UploadResponse:
    # This endpoint is meant for your Next.js app.
    # Next.js gives us a doc_id and a public download_url for the PDF.
    client = get_endee()
    ensure_index(client)

    if not req.doc_id:
        raise ValueError("doc_id is required")
    if not req.download_url:
        raise ValueError("download_url is required")

    # Download the PDF bytes
    resp = __import__("requests").get(req.download_url, timeout=60)
    if resp.status_code != 200:
        raise RuntimeError(f"Failed to download PDF: {resp.status_code}")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(resp.content)
        tmp_path = tmp.name

    try:
        text = read_pdf_text(tmp_path)
        chunks = chunk_text(text, chunk_size=900, chunk_overlap=150)

        if not chunks:
            return UploadResponse(pdf_id=req.doc_id, chunks_indexed=0)

        vectors = embed_texts(chunks)

        payload = []
        for i, (chunk, vec) in enumerate(zip(chunks, vectors)):
            vector_id = f"{req.doc_id}-{i}"
            payload.append(
                {
                    "id": vector_id,
                    "vector": vec,
                    "meta": chunk,
                    "filter": "{\"pdf_id\": \"" + req.doc_id + "\"}",
                }
            )

        client.insert_vectors(settings.endee_index_name, payload)
        return UploadResponse(pdf_id=req.doc_id, chunks_indexed=len(chunks))

    finally:
        try:
            os.remove(tmp_path)
        except Exception:
            pass


@app.post("/delete_pdf")
def delete_pdf(req: DeletePdfRequest) -> dict:
    client = get_endee()
    ensure_index(client)

    # Delete all vectors for this PDF using Endee's filter delete endpoint.
    deleted = client.delete_vectors_by_filter(
        settings.endee_index_name,
        [{"pdf_id": {"$eq": req.doc_id}}],
    )
    return {"success": True, "deleted": deleted}


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest) -> SearchResponse:
    client = get_endee()
    ensure_index(client)

    try:
        qvec = embed_text(req.query)
        # If pdf_id is provided, we only search inside that one PDF's chunks.
        filter_array = None
        if req.pdf_id:
            filter_array = [{"pdf_id": {"$eq": req.pdf_id}}]

        results = client.search(
            index_name=settings.endee_index_name,
            query_vector=qvec,
            k=req.top_k,
            include_vectors=False,
            filter_array=filter_array,
        )

        return SearchResponse(query=req.query, results=results)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    client = get_endee()
    ensure_index(client)

    try:
        qvec = embed_text(req.query)
        # If pdf_id is provided, we only search inside that one PDF's chunks.
        filter_array = None
        if req.pdf_id:
            filter_array = [{"pdf_id": {"$eq": req.pdf_id}}]

        results = client.search(
            index_name=settings.endee_index_name,
            query_vector=qvec,
            k=req.top_k,
            include_vectors=False,
            filter_array=filter_array,
        )

        contexts = []
        for r in results:
            txt = r.get("meta_text", "")
            if txt:
                contexts.append(txt)

        answer = answer_with_openai(req.query, contexts)
        sources = make_sources(results)

        return ChatResponse(query=req.query, answer=answer, sources=sources)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
