# PDF to AI Chat using Endee Vector Database (Python)

This is a **beginner-friendly** Python backend that lets you:

- Upload a PDF
- Split it into small text chunks
- Convert each chunk into an embedding (vector)
- Store the vectors in **Endee Vector Database**
- Ask questions using **Semantic Search** and **RAG (Retrieval Augmented Generation)**

This project is designed for a fresher-level AI/ML assignment.

---

## Project Overview

You have 2 parts:

- **Endee server (Vector DB)** running on `http://localhost:8080`
- **Python backend (FastAPI)** running on `http://localhost:8000`

The Python backend talks to Endee using Endee's REST API:

- Create index: `POST /api/v1/index/create`
- Insert vectors: `POST /api/v1/index/<index>/vector/insert`
- Search vectors: `POST /api/v1/index/<index>/search`

---

## Brief System Design

1. **PDF Upload**
   - You upload a PDF to the backend.

2. **Text Extraction + Chunking**
   - We extract PDF text using `pypdf`.
   - We split text into chunks (so each chunk fits into embedding models).

3. **Embeddings**
   - We generate embeddings using `sentence-transformers/all-MiniLM-L6-v2`.
   - Dimension is **384**, so the Endee index is created with `dim=384`.

4. **Store in Endee**
   - Each chunk becomes 1 vector in Endee.
   - We store the chunk text in the `meta` field (so we can retrieve it later).
   - We store a simple filter JSON like `{"pdf_id": "..."}`.

5. **Semantic Search**
   - For a user question, we embed the question.
   - We search Endee for the most similar vectors.

6. **RAG Chat**
   - We take the top matching chunk texts.
   - We send them as context to an LLM (OpenAI) to generate an answer.

---

## Folder Structure

```
python_backend/
  app/
    __init__.py
    main.py          # FastAPI endpoints
    endee_client.py  # Calls Endee REST API
    pdf_utils.py     # Read PDF + chunk text
    embeddings.py    # Create embeddings locally
    rag.py           # RAG prompt + OpenAI call
    config.py        # Environment variables
  requirements.txt
  run_backend.ps1
  README.md
```

---

## Setup Instructions (Windows)

### 1) Start Endee (Vector Database)

Endee must be running first.

Option A (recommended): Use the repo's `docker-compose.yml`:

```powershell
# Run this from the repo root (the folder that contains docker-compose.yml)
docker compose up -d
```

Option B: Run from Docker Hub image:

```powershell
docker run --ulimit nofile=100000:100000 -p 8080:8080 -v ./endee-data:/data --name endee-server --restart unless-stopped endeeio/endee-server:latest
```

Test Endee:

- Open: `http://localhost:8080`
- Or run:

```powershell
curl http://localhost:8080/api/v1/health
```

### 2) Create your environment variables

This repo ignores `.env*` files, so create environment variables in PowerShell.

Minimal variables:

```powershell
$env:ENDEE_BASE_URL = "http://localhost:8080"
$env:ENDEE_INDEX_NAME = "pdf-chat-index"
$env:ENDEE_SPACE_TYPE = "cosine"
$env:ENDEE_VECTOR_DIM = "384"
```

If you enabled Endee auth token (`NDD_AUTH_TOKEN`), also set:

```powershell
$env:ENDEE_AUTH_TOKEN = "your_token"
```

If you want RAG answers (LLM), set OpenAI:

```powershell
$env:OPENAI_API_KEY = "your_openai_key"
$env:OPENAI_CHAT_MODEL = "gpt-4o-mini"
```

### 3) Run the Python backend

From `python_backend/`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend URL:

- `http://127.0.0.1:8000/docs` (Swagger UI)

---

## How to Use (API)

### 1) Upload a PDF

```powershell
curl -X POST "http://127.0.0.1:8000/upload_pdf" -F "file=@C:\\path\\to\\your.pdf"
```

Response example:

```json
{
  "pdf_id": "c5a1...",
  "chunks_indexed": 42
}
```

### 2) Semantic Search

```powershell
curl -X POST "http://127.0.0.1:8000/search" -H "Content-Type: application/json" -d '{"query":"What is this PDF about?","top_k":5}'
```

Search inside a specific PDF only:

```powershell
curl -X POST "http://127.0.0.1:8000/search" -H "Content-Type: application/json" -d '{"query":"Summarize chapter 2","top_k":5,"pdf_id":"YOUR_PDF_ID"}'
```

### 3) RAG Chat

```powershell
curl -X POST "http://127.0.0.1:8000/chat" -H "Content-Type: application/json" -d '{"query":"Explain the main topic in simple words","top_k":5,"pdf_id":"YOUR_PDF_ID"}'
```

---

## Example Prompts (for testing)

Use these in `/search` or `/chat`:

- "Give me a 3 line summary of this document"
- "What are the key points mentioned?"
- "What is the conclusion?"
- "List important definitions in this PDF"
- "Explain the topic like I am a beginner"

---

## Notes

- This project generates embeddings **locally** (no cost). It may download the model the first time.
- Endee search results return MessagePack. The backend decodes it using `msgpack`.
- If `OPENAI_API_KEY` is not set, `/chat` will still retrieve relevant chunks, but it will not generate an AI answer.

---

## Submission Checklist (Tap Academy)

- Endee running locally (Docker)
- Python backend running (FastAPI)
- Upload at least 1 PDF
- Run semantic search
- Run RAG chat (optional OpenAI)
