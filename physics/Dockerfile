# AXIOM Urban V3.0 - Physics Engine Dockerfile (Optimized)
# Multi-stage build with layer caching for production deployment

# Build stage
FROM python:3.12-slim-bookworm AS builder

WORKDIR /app

# Install build dependencies only
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Upgrade pip and install build tools
RUN pip install --upgrade pip setuptools wheel

# Install grpcio-tools for proto compilation (pin to match runtime grpcio)
RUN pip install grpcio-tools==1.76.0

# Copy proto files and generate stubs (single source-of-truth: /protos)
COPY protos/ /app/protos/
RUN mkdir -p /app/app && \
    python -m grpc_tools.protoc \
    -I/app/protos \
    --python_out=/app/app \
    --grpc_python_out=/app/app \
    /app/protos/physics.proto && \
    sed -i 's/import physics_pb2/from app import physics_pb2/' /app/app/physics_pb2_grpc.py

# Copy requirements and install dependencies
# Copy requirements and install dependencies
COPY physics/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Test stage (not used in production deploys)
FROM builder AS test
WORKDIR /app
COPY physics/app/ /app/app/
RUN mkdir -p /app/physics
COPY physics/__init__.py /app/physics/__init__.py
COPY physics/app/ /app/physics/app/
COPY physics/tests/ /app/tests/
RUN pip install --no-cache-dir pytest
ENV PYTHONPATH="/app"
CMD ["python", "-m", "pytest", "-q", "/app/tests"]

# Production stage (final/default)
FROM python:3.12-slim-bookworm AS production

WORKDIR /app

# Install only runtime dependencies and SUMO
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    sumo \
    sumo-tools \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Set SUMO environment
ENV SUMO_HOME=/usr/share/sumo
ENV PATH="${SUMO_HOME}/bin:${PATH}"

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code first
COPY physics/app/ /app/app/

# Overlay generated stubs from builder so proto build is the source-of-truth
COPY --from=builder /app/app /app/app

# Expose gRPC port
EXPOSE 50051

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import grpc; ch = grpc.insecure_channel('localhost:50051'); grpc.channel_ready_future(ch).result(timeout=5)" || exit 1

# Run the gRPC server
CMD ["python", "-m", "app.server", "--port", "50051", "--workers", "2"]
