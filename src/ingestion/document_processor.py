import logging
import os
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader, TextLoader, Docx2txtLoader, UnstructuredPowerPointLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.config import settings
from src.ingestion.minio_loader import MinIOLoader

logger = logging.getLogger(__name__)

LOADER_MAP = {
    ".pdf": PyPDFLoader,
    ".txt": TextLoader,
    ".md": TextLoader,
    ".docx": Docx2txtLoader,
    ".pptx": UnstructuredPowerPointLoader,
}


def load_file(file_path: str, metadata: dict) -> list[Document]:
    ext = Path(file_path).suffix.lower()
    loader_cls = LOADER_MAP.get(ext)
    if not loader_cls:
        logger.warning("Unsupported file type: %s", ext)
        return []
    try:
        loader = loader_cls(file_path)
        docs = loader.load()
        for doc in docs:
            doc.metadata.update(metadata)
        return docs
    except Exception as e:
        logger.error("Failed to load %s: %s", file_path, e)
        return []
    finally:
        try:
            os.unlink(file_path)
        except OSError:
            pass


def chunk_documents(documents: list[Document]) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    return splitter.split_documents(documents)


def fetch_and_chunk_from_minio(prefix: str = "") -> list[Document]:
    """Fetch all docs from MinIO, parse and chunk them."""
    loader = MinIOLoader()
    objects = loader.list_objects(prefix=prefix)

    if not objects:
        logger.warning("No supported documents found in MinIO bucket '%s'", loader.bucket)
        return []

    logger.info("Found %d document(s) in MinIO", len(objects))
    all_chunks: list[Document] = []

    for obj in objects:
        file_path, metadata = loader.download_object(obj["name"])
        raw_docs = load_file(file_path, metadata)
        if raw_docs:
            chunks = chunk_documents(raw_docs)
            logger.info("  %s -> %d chunks", obj["name"], len(chunks))
            all_chunks.extend(chunks)

    logger.info("Total chunks: %d", len(all_chunks))
    return all_chunks
