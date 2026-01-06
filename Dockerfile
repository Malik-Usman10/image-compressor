# Use an official Python runtime as a parent image
FROM python:3.11-slim as builder

# Set the working directory
WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y \
    libjpeg-dev \
    zlib1g-dev \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies to a local path
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt \
    && pip install --user --no-cache-dir aiosqlite pydantic-settings jinja2 python-multipart uvicorn

# Second stage: final image
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/home/compressor/.local/bin:${PATH}"

# Install runtime dependencies for Pillow
RUN apt-get update && apt-get install -y \
    libjpeg62-turbo \
    zlib1g \
    && rm -rf /var/lib/apt/lists/*

# Create a non-root user and setup app directory
RUN useradd -m compressor
WORKDIR /home/compressor/app

# Copy installed packages from builder
COPY --from=builder /root/.local /home/compressor/.local

# Copy application code
COPY --chown=compressor:compressor . .

# Ensure data and logs directories exist and are writable
RUN mkdir -p data logs && chown -R compressor:compressor data logs

USER compressor

# Expose the port
EXPOSE 8000

# Run the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
