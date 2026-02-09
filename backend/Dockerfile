# AXIOM Urban V4.0 - Backend API Dockerfile (Optimized)
# Multi-stage build with layer caching for production deployment

# Build stage
FROM python:3.12-slim-bookworm AS builder

WORKDIR /app

# Install build dependencies only
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Upgrade pip and install build tools
RUN pip install --upgrade pip setuptools wheel

# Install grpcio-tools for proto compilation (pin to match runtime grpcio)
RUN pip install grpcio-tools==1.76.0

# Copy proto files and generate stubs
COPY protos/ /app/protos/
RUN mkdir -p /app/app/generated && \
    python -m grpc_tools.protoc \
    -I/app/protos \
    --python_out=/app/app/generated \
    --grpc_python_out=/app/app/generated \
    /app/protos/physics.proto && \
    sed -i 's/^import physics_pb2 as physics__pb2/from app.generated import physics_pb2 as physics__pb2/' /app/app/generated/physics_pb2_grpc.py && \
    touch /app/app/generated/__init__.py

# Copy requirements and install dependencies
COPY backend/requirements.txt .
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Ensure CPU-only torch is installed (sentence-transformers pulls torch; the default PyPI build may fetch CUDA wheels).
# Oracle VM deployments are CPU-first, and this keeps images smaller and builds more reliable.
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.10.0+cpu

RUN pip install --no-cache-dir -r requirements.txt

# Test stage (not used in production deploys)
FROM builder AS test
WORKDIR /app
ENV PATH="/opt/venv/bin:$PATH"
ENV RAG_ENABLED=false
ENV DB_INIT_ON_STARTUP=false
# Ensure pytest/ruff configs are present so container test runs match local behavior.
COPY backend/pytest.ini /app/pytest.ini
COPY backend/pyproject.toml /app/pyproject.toml
COPY backend/app /app/backend/app
COPY backend/tests /app/backend/tests
COPY backend/sprint5_demo.py /app/backend/sprint5_demo.py
# Cost model default rates (deployment tests + report generation expect this path to exist).
COPY backend/data /app/data
# Some deployment/unit tests assert the repo-relative path exists too.
COPY backend/data /app/backend/data
# Deployment/ops tests expect repo-root scripts present.
COPY scripts /app/scripts
# Deployment/docker-config tests expect active Dockerfiles at repo-root-relative paths.
COPY docker-compose.prod.yml /app/docker-compose.prod.yml
COPY docker-compose.yml /app/docker-compose.yml
COPY docker-compose.test.yml /app/docker-compose.test.yml
COPY backend/Dockerfile /app/backend/Dockerfile
COPY physics/Dockerfile /app/physics/Dockerfile
COPY nginx/Dockerfile.prod /app/nginx/Dockerfile.prod
COPY nginx/nginx.prod.conf /app/nginx/nginx.prod.conf
# CI-style drift check relies on having all proto copies present.
COPY backend/protos/ /app/protos_backend/
COPY physics/protos/ /app/protos_physics/
COPY backend/alembic.ini /app/alembic.ini
COPY backend/alembic /app/alembic
RUN pip install --no-cache-dir pytest pytest-asyncio pytest-timeout httpx aiosqlite
ENV PYTHONPATH="/app/backend:/app"
CMD ["python", "-m", "pytest", "-q", "/app/backend/tests"]

# Production stage (final/default)
FROM python:3.12-slim-bookworm AS production

WORKDIR /app

# Install only runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    libpango-1.0-0 \
    libpangoft2-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-2.0-0 \
    libcairo2 \
    fonts-liberation \
    shared-mime-info \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Copy virtualenv from builder
COPY --from=builder /opt/venv /opt/venv

# Create non-root user
RUN useradd --create-home --shell /bin/bash axiom && \
    mkdir -p /var/lib/axiom/reports && \
    chown -R axiom:axiom /var/lib/axiom /app

# Copy application code first
COPY --chown=axiom:axiom backend/app /app/app

# Copy data-driven design catalog (used by /api/v1/designs/catalog and matcher fallbacks)
COPY --chown=axiom:axiom backend/design_catalog /app/design_catalog

# Cost model rates data (India DSR/PWD). Kept separate from app code for easy override.
COPY --chown=axiom:axiom backend/data /app/data

# Overlay generated stubs from builder so proto build is the source-of-truth
COPY --from=builder --chown=axiom:axiom /app/app/generated /app/app/generated

# Copy Alembic migration config and scripts
COPY --chown=axiom:axiom backend/alembic.ini /app/alembic.ini
COPY --chown=axiom:axiom backend/alembic /app/alembic

# Copy physics/economics_engine.py for cross-service cost calculations
# (used by tool_router.py via lazy import: from physics.economics_engine import EconomicsEngine)
COPY --chown=axiom:axiom physics/__init__.py /app/physics/__init__.py
COPY --chown=axiom:axiom physics/economics_engine.py /app/physics/economics_engine.py

# Switch to non-root user
USER axiom

# Make sure scripts use venv
ENV PATH="/opt/venv/bin:$PATH"

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

# Run the application
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--loop", "uvloop"]
