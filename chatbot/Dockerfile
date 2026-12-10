# syntax=docker/dockerfile:1
# =============================================================================
# JIIT Placement — chatbot image (FastAPI + deterministic/hybrid retrieval).
#
# The image is built on the CI runner, never on the 2 GB EC2 box. It carries
# the CPU-only PyTorch build and the BAAI/bge-small-en-v1.5 embedding model so
# a request never downloads anything at runtime.
# =============================================================================
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/opt/hf \
    OMP_NUM_THREADS=1 \
    MALLOC_ARENA_MAX=2 \
    TOKENIZERS_PARALLELISM=false

WORKDIR /app

# `find_repo_root()` walks up from the package until it finds both `chatbot/`
# and `frontend/`; the empty frontend marker keeps that contract in the image.
COPY chatbot/pyproject.toml chatbot/README.md /app/chatbot/
COPY chatbot/src /app/chatbot/src
COPY chatbot/database-knowledge-base /app/chatbot/database-knowledge-base
RUN mkdir -p /app/frontend

# CPU-only torch first: the default Linux wheel pulls the CUDA stack (several
# GB) that a 2 GB production box can neither store nor use.
RUN pip install --no-cache-dir \
      --index-url https://download.pytorch.org/whl/cpu \
      "torch>=2.2,<3"

# Editable install keeps `__file__` inside /app/chatbot/src, so the repository
# path helper still resolves the knowledge base at runtime.
RUN pip install --no-cache-dir -e /app/chatbot

# Bake the embedding model into the image (HF_HOME above).
RUN python -c "from sentence_transformers import SentenceTransformer; \
SentenceTransformer('BAAI/bge-small-en-v1.5')"

EXPOSE 8001

HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/healthz', timeout=8)"

# One worker: the dense model is a per-process singleton and the box is small.
CMD ["python", "-m", "uvicorn", "jiit_chatbot.api.app:app", \
     "--host", "0.0.0.0", "--port", "8001", "--workers", "1"]
