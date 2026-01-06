# Dockerized Image Compressor

A modern, fault-tolerant image compression tool with a web interface. It allows you to select a directory, compress all images within its tree while preserving hierarchy, and monitor progress in real-time.

### Output Location and Permissions

By default, the application tries to create the output directory as a sibling to the input directory (e.g., `/images` becomes `/images_compressed`).

**In Docker environments:**
If the application lacks write permissions for the parent directory (like the root `/`), it will **automatically redirect** the output to the protected `data/output` directory inside the container. This ensures that your jobs always succeed even if you don't mount a writable parent volume for every job.

You can find these fallback outputs in the mapped `data` volume on your host machine.

## Features

- **Recursive Compression**: Process entire directory trees.
- **Format Preservation**: Supports JPEG, PNG, and WebP.
- **Fault-Tolerant**: Resumes incomplete jobs after restarts.
- **Non-Destructive**: Creates a mirrored output structure without modifying originals.
- **Premium UI**: Clean, responsive dark-themed interface with progress tracking.
- **Dockerized**: Easy deployment with Docker and Docker Compose.

## Getting Started

### Prerequisites

- Docker and Docker Compose
- Or Python 3.11+ (if running locally)

### Running with Docker

1. **Build and start the container:**
   ```bash
   docker-compose up -d
   ```

2. **Access the UI:**
   Open [http://localhost:8000](http://localhost:8000) in your browser.

3. **Mount your images:**
   Update `docker-compose.yml` to mount your image directories as volumes.

### Running Locally

1. **Set up a virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   pip install aiosqlite pydantic-settings jinja2 python-multipart uvicorn
   ```

3. **Start the application:**
   ```bash
   uvicorn app.main:app --reload
   ```

## Configuration

Environment variables can be set in `.env` or passed directly to Docker Compose:

- `PORT`: Server port (default: 8000)
- `HOST`: Server host (default: 0.0.0.0)
- `DATABASE_PATH`: Path to SQLite database
- `LOG_FILE`: Path to application logs
- `WORKER_THREADS`: Number of concurrent compression workers

## Usage

1. **Browse**: Enter a directory path to see its contents.
2. **Select**: Navigate to the directory you want to compress.
3. **Configure**: Set image quality (1-100) and output suffix.
4. **Compress**: Start the job and monitor progress bars.
5. **Verify**: Once complete, processed directories will show space-saving statistics.

## License

MIT
