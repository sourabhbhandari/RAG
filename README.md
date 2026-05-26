# RAG System

Retrieval-Augmented Generation using **MinIO** (document storage), **Qdrant** (vector DB), **LangChain** (AI framework), and **Claude Sonnet 4.6** (LLM).

## Architecture

```
Documents → MinIO → LangChain Loader → Chunker → HuggingFace Embeddings → Qdrant
Query → HuggingFace Embeddings → Qdrant Similarity Search → Claude Sonnet 4.6 → Answer
```

## Quick Start

### 1. Set your API key

```bash
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY=sk-ant-...
```

### 2. Start all services

```bash
docker compose up --build
```

Services:
| Service | URL |
|---------|-----|
| RAG API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |
| MinIO Console | http://localhost:9001 (minioadmin/minioadmin) |
| Qdrant UI | http://localhost:6333/dashboard |

### 3. Upload documents

```bash
# Via API
curl -F "file=@/path/to/your.pdf" http://localhost:8000/upload

# Or via MinIO Console at http://localhost:9001
```

### 4. Ingest (embed + store in Qdrant)

```bash
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{"prefix": ""}'
```

### 5. Query

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What is this document about?"}'
```

Streaming response:
```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "Summarize the key points", "stream": true}'
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/documents` | List documents in MinIO |
| POST | `/upload` | Upload a document to MinIO |
| POST | `/ingest` | Embed & store documents from MinIO into Qdrant |
| POST | `/query` | Query the RAG pipeline |
| GET | `/collection/info` | Qdrant collection stats |

## CLI Ingestion (without Docker)

```bash
pip install -r requirements.txt

# Ingest all docs
python scripts/ingest.py

# Upload a file then ingest
python scripts/ingest.py --upload ./report.pdf

# Ingest a subfolder prefix
python scripts/ingest.py --prefix reports/
```

## Supported File Types

`.pdf`, `.txt`, `.md`, `.docx`, `.pptx`

## Configuration

All settings are in `.env`. Key ones:

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | — | Required |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | HuggingFace model (384-dim) |
| `CHUNK_SIZE` | `1000` | Characters per chunk |
| `TOP_K` | `5` | Retrieved chunks per query |
| `MINIO_BUCKET` | `documents` | MinIO bucket name |
| `QDRANT_COLLECTION` | `rag_documents` | Qdrant collection name |
