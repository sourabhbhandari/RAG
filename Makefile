.PHONY: build-base build up down logs restart clean

# ── Step 1: build the heavy base image (deps + embedding model, run ONCE) ───
build-base:
	docker build \
	  --progress=plain \
	  -f Dockerfile.base \
	  -t rag-base:latest \
	  .

# ── Step 2: build the thin app image (just copies src/, fast rebuild) ────────
build:
	docker build \
	  --progress=plain \
	  -t rag-app:latest \
	  .

# ── Run all services ─────────────────────────────────────────────────────────
up:
	docker compose up

# Rebuild app image then start
redeploy: build up

# ── Helpers ──────────────────────────────────────────────────────────────────
down:
	docker compose down

logs:
	docker compose logs -f app

restart:
	docker compose restart app

# Remove containers, networks, and volumes (destructive — asks for confirmation)
clean:
	docker compose down -v --remove-orphans
	docker rmi -f rag-app:latest rag-base:latest 2>/dev/null || true
