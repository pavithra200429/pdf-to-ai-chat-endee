# PDF-to-Chat with Endee (Vector Database)

Upload PDFs, index them into **Endee** (https://github.com/endee-io/endee), and chat with them using **semantic search + RAG**.

This repository includes:

- A **Next.js** app (UI + auth + orchestration)
- A **Python FastAPI** backend (PDF parsing, chunking, embeddings, Endee REST client)
- The **Endee server** source (C++), plus Docker/infra to run it locally

---

## Project overview and purpose

This project demonstrates a complete AI document workflow:

- **Document ingestion** (PDF upload)
- **Chunking + embeddings** (SentenceTransformers)
- **Vector indexing + filtering** (Endee)
- **Retrieval Augmented Generation** (LangChain + LLM)

Practical use-cases:

- Document chat / “ask my PDF”
- Semantic search over personal/company docs
- RAG-powered knowledge bases

---

## System design, architecture, and data flow

### Services (local)

- **Endee server**: `http://localhost:8080`
- **Python backend**: `http://127.0.0.1:8000`
- **Next.js app**: `http://localhost:3000`

### Storage

- **Vercel Blob**: stores the raw PDF bytes
- **Firestore**:
  - File metadata: `users/<clerkUserId>/files/<docId>`
  - Chat messages: `users/<clerkUserId>/files/<docId>/chat/*`
- **Endee**: stores the chunk embeddings

### Upload → index → chat (high-level)

1. **Upload**
   - The UI uploads a PDF to Vercel Blob (via `app/api/upload/route.ts`).

2. **Save metadata**
   - The UI stores file metadata in Firestore (name/size/type/downloadUrl/blob ref).

3. **Index into Endee**
   - The Next.js server action `actions/generateEmbeddings.ts` calls:
     - `helpers/generateEmbeddingsInPVS.ts`
     - which calls the Python backend `POST /index_from_url`.
   - The Python backend downloads the PDF from `download_url`, extracts text, chunks it, embeds it, and inserts vectors into Endee.

4. **Ask a question (RAG)**
   - The UI calls `actions/askQuestion.ts`.
   - Messages are stored in Firestore.
   - `helpers/generateLangchainResponse.ts` creates a LangChain retrieval chain:
     - It retrieves top-k chunks by calling Python `POST /search`.
     - It then calls the LLM to generate an answer using the retrieved chunk text as context.

5. **Delete**
   - `DELETE /api/files/[id]` deletes:
     - The PDF blob
     - The vectors in Endee (Python `POST /delete_pdf`)
     - Firestore chat + file metadata

---

## How Endee is used as the vector database

Endee is accessed **only via REST** from the Python backend (the Next.js app never calls Endee directly).

### Indexing

- **Create index (idempotent)**:
  - `POST /api/v1/index/create`

- **Insert vectors**:
  - `POST /api/v1/index/<index>/vector/insert`

Each PDF chunk becomes a vector record:

- `id`: `<docId>-<chunkNumber>`
- `vector`: embedding array (`ENDEE_VECTOR_DIM`)
- `meta`: chunk text (stored so it can be retrieved)
- `filter`: a JSON string used for filtering, e.g. `{ "pdf_id": "<docId>" }`

### Search (MessagePack)

- **Search endpoint**:
  - `POST /api/v1/index/<index>/search`

- **MessagePack**:
  - Endee returns `Content-Type: application/msgpack`.
  - The Python backend decodes this using `msgpack` and returns clean JSON to the Next.js app.

- **Filters**:
  - The Python backend can pass a filter array such as:

    ```json
    [{ "pdf_id": { "$eq": "<docId>" } }]
    ```

  - This restricts retrieval to a single uploaded PDF.

### Deletion by filter

- **Delete endpoint**:
  - `DELETE /api/v1/index/<index>/vectors/delete`

The Python backend deletes all vectors for a PDF by passing the same filter array.

---

## Setup and installation (Windows)

### 1) Start Endee (Vector DB)

From repo root:

```powershell
docker compose up -d
```

Health check:

```powershell
curl http://localhost:8080/api/v1/health
```

### 2) Start the Python backend

```powershell
cd python_backend

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

$env:ENDEE_BASE_URL = "http://localhost:8080"
$env:ENDEE_INDEX_NAME = "pdf-chat-index"
$env:ENDEE_SPACE_TYPE = "cosine"
$env:ENDEE_VECTOR_DIM = "768"
$env:EMBEDDING_MODEL_NAME = "sentence-transformers/all-mpnet-base-v2"

uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Swagger docs:

- `http://127.0.0.1:8000/docs`

### 3) Start the Next.js app

From repo root:

```powershell
npm install

$env:PYTHON_BACKEND_URL = "http://127.0.0.1:8000"

npm run dev
```

Open:

- `http://localhost:3000`

---

## Required environment variables (summary)

The app relies on these providers:

- Clerk (auth)
- Firebase / Firestore (metadata + chat)
- Vercel Blob (PDF storage)
- Groq (LLM via LangChain)

Configure these in your environment (or a local `.env` file you do not commit).

---

## Usage examples

### UI flow

1. Sign in
2. Upload a PDF
3. Wait for indexing to complete
4. Ask questions in the chat panel

### Python API (optional)

Upload:

```powershell
curl -X POST "http://127.0.0.1:8000/upload_pdf" -F "file=@C:\\path\\to\\your.pdf"
```

Search:

```powershell
curl -X POST "http://127.0.0.1:8000/search" -H "Content-Type: application/json" -d '{"query":"What is this PDF about?","top_k":5}'
```

---

## AI/ML workflow details

1. **Chunk**: split extracted PDF text into overlapping chunks.
2. **Embed**: create embeddings for each chunk.
3. **Index**: insert chunk vectors into Endee with a `pdf_id` filter.
4. **Retrieve**: embed the user query and vector-search Endee (optionally filtered by `pdf_id`).
5. **Generate**: pass retrieved chunks as context to the LLM to produce a grounded answer.

Extensions:

- Recommendations: search across documents (no `pdf_id` filter) and rank similar docs.
- Agentic workflows: add tool calls that retrieve from Endee as part of multi-step reasoning.
