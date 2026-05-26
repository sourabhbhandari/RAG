import logging
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from src.ingestion.document_processor import fetch_and_chunk_from_minio
from src.ingestion.minio_loader import MinIOLoader
from src.rag.pipeline import query, query_stream
from src.vectorstore.qdrant_store import collection_info, ingest_documents

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("RAG service starting up")
    try:
        loader = MinIOLoader()
        loader.ensure_bucket()
        logger.info("MinIO bucket ready: %s", loader.bucket)
    except Exception as e:
        logger.warning("MinIO check failed (will retry on first request): %s", e)
    yield
    logger.info("RAG service shutting down")


app = FastAPI(
    title="RAG Service",
    description="Retrieval-Augmented Generation with MinIO, Qdrant, and Claude Sonnet 4.6",
    version="1.0.0",
    lifespan=lifespan,
)


# ── Request / Response models ────────────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str
    stream: bool = False


class QueryResponse(BaseModel):
    answer: str
    sources: list[dict]


class IngestRequest(BaseModel):
    prefix: str = ""


class IngestResponse(BaseModel):
    status: str
    chunks_ingested: int
    message: str


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/collection/info")
async def get_collection_info():
    """Return stats about the Qdrant collection."""
    return collection_info()


@app.post("/ingest", response_model=IngestResponse)
async def ingest(request: IngestRequest):
    """Fetch documents from MinIO, embed them, and store in Qdrant."""
    try:
        chunks = fetch_and_chunk_from_minio(prefix=request.prefix)
        if not chunks:
            return IngestResponse(
                status="ok",
                chunks_ingested=0,
                message="No documents found in MinIO. Upload files to the bucket and retry.",
            )
        count = ingest_documents(chunks)
        return IngestResponse(
            status="ok",
            chunks_ingested=count,
            message=f"Successfully ingested {count} chunks from {len(set(c.metadata.get('source', '') for c in chunks))} document(s).",
        )
    except Exception as e:
        logger.exception("Ingestion failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query")
async def query_endpoint(request: QueryRequest):
    """Query the RAG pipeline. Supports streaming with stream=true."""
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="question must not be empty")

    if request.stream:
        async def event_stream():
            async for chunk in query_stream(request.question):
                yield f"data: {chunk}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    try:
        result = query(request.question)
        return result
    except Exception as e:
        logger.exception("Query failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    """Upload a document directly to MinIO via the API."""
    try:
        content = await file.read()
        loader = MinIOLoader()
        loader.upload_bytes(
            data=content,
            object_name=file.filename,
            content_type=file.content_type or "application/octet-stream",
        )
        return {"status": "ok", "object": file.filename, "size": len(content)}
    except Exception as e:
        logger.exception("Upload failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/documents")
async def list_documents(prefix: str = ""):
    """List all documents stored in MinIO."""
    try:
        loader = MinIOLoader()
        objects = loader.list_objects(prefix=prefix)
        return {"bucket": loader.bucket, "count": len(objects), "documents": objects}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
