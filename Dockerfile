# ── App image — built on top of the pre-built base ──────────────────────────
# Build the base first:  docker build -f Dockerfile.base -t rag-base:latest .
# Then build this:       docker build -t rag-app:latest .
FROM rag-base:latest

WORKDIR /app

COPY src/ ./src/
COPY scripts/ ./scripts/

EXPOSE 8000

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
