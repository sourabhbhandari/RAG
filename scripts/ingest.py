#!/usr/bin/env python3
"""
CLI ingestion script — run outside Docker to trigger ingestion.

Usage:
    python scripts/ingest.py                # ingest all documents
    python scripts/ingest.py --prefix reports/   # ingest a subfolder
    python scripts/ingest.py --upload ./my.pdf   # upload a file then ingest
"""

import argparse
import sys
from pathlib import Path

# Allow running from the repo root
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

from src.ingestion.document_processor import fetch_and_chunk_from_minio
from src.ingestion.minio_loader import MinIOLoader
from src.vectorstore.qdrant_store import collection_info, ingest_documents


def main():
    parser = argparse.ArgumentParser(description="Ingest documents from MinIO into Qdrant")
    parser.add_argument("--prefix", default="", help="MinIO object prefix to filter")
    parser.add_argument("--upload", metavar="FILE", help="Upload a local file to MinIO before ingesting")
    args = parser.parse_args()

    loader = MinIOLoader()
    loader.ensure_bucket()

    if args.upload:
        path = Path(args.upload)
        if not path.exists():
            print(f"[ERROR] File not found: {path}")
            sys.exit(1)
        print(f"Uploading {path.name} to MinIO...")
        loader.upload_object(str(path), path.name)
        print(f"  Uploaded: {path.name}")

    print(f"\nFetching documents from MinIO bucket '{loader.bucket}' (prefix='{args.prefix}')...")
    chunks = fetch_and_chunk_from_minio(prefix=args.prefix)

    if not chunks:
        print("No documents found. Upload files to MinIO and retry.")
        sys.exit(0)

    print(f"Ingesting {len(chunks)} chunks into Qdrant...")
    count = ingest_documents(chunks)
    print(f"Done. Ingested {count} chunks.")

    info = collection_info()
    print(f"\nCollection stats: {info}")


if __name__ == "__main__":
    main()
