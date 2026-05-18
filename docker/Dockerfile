# =============================================================================
# Stage 1 — Builder
# =============================================================================
FROM python:3.12-slim AS builder

WORKDIR /build

# Install build dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir --prefix=/install -r requirements.txt

# =============================================================================
# Stage 2 — Runtime
# =============================================================================
FROM python:3.12-slim AS runtime

# Create non-root user
RUN groupadd --gid 1000 diffuse && \
    useradd --uid 1000 --gid 1000 --create-home --shell /bin/bash diffuse

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Copy application source
COPY --chown=diffuse:diffuse src/ /home/diffuse/src/
COPY --chown=diffuse:diffuse pyproject.toml /home/diffuse/

WORKDIR /home/diffuse/src

# Switch to non-root user
USER diffuse

# Expose API port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# Start the API server
CMD ["uvicorn", "diffuse.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
