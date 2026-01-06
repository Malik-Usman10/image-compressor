"""Main FastAPI application entry point."""

import logging
import signal
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import get_config
from app.database import init_database
from app.state_manager import StateManager
from app.worker_queue import WorkerQueue
from app.job_manager import JobManager
from app.directory_browser import DirectoryBrowser
from app.progress_tracker import ProgressTracker
from app.api import create_api_router
from app.logging_config import setup_logging

logger = logging.getLogger(__name__)

# Global instances for module-level access (will be initialized in lifespan)
state_manager = None
worker_queue = None
job_manager = None
directory_browser = DirectoryBrowser() # Can be initialized early
progress_tracker = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    global state_manager, worker_queue, job_manager, directory_browser, progress_tracker
    
    # Load configuration
    config = get_config()
    
    # Set up logging
    setup_logging(config.log_level, config.log_file)
    logger.info(f"Starting application with config: port={config.port}, workers={config.worker_threads}")
    
    # Ensure directories exist
    Path(config.database_path).parent.mkdir(parents=True, exist_ok=True)
    Path(config.log_file).parent.mkdir(parents=True, exist_ok=True)
    
    # Initialize database
    db = await init_database(config.database_path)
    logger.info(f"Database initialized at {config.database_path}")
    
    # Initialize components
    state_manager = StateManager(db)
    worker_queue = WorkerQueue(
        max_workers=config.worker_threads,
        state_manager=state_manager,
    )
    job_manager = JobManager(
        state_manager=state_manager,
        worker_queue=worker_queue,
        base_data_dir=str(Path(config.database_path).parent),
    )
    progress_tracker = ProgressTracker(state_manager)
    
    # Store in app state for API routes
    app.state.state_manager = state_manager
    app.state.worker_queue = worker_queue
    app.state.job_manager = job_manager
    app.state.directory_browser = directory_browser
    app.state.progress_tracker = progress_tracker
    
    # Resume incomplete jobs
    logger.info("Resuming incomplete jobs...")
    resumed_jobs = await job_manager.resume_jobs()
    logger.info(f"Resumed {len(resumed_jobs)} incomplete jobs")
    
    # Set up signal handlers for graceful shutdown
    try:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(shutdown(app)))
    except (RuntimeError, ValueError) as e:
        logger.warning(f"Could not set up signal handlers: {e}. This is expected if not running in the main thread.")
    
    yield
    
    # The shutdown logic is now handled by the shutdown function called by signal handlers.
    # This block will only be reached if the context manager exits normally, not via signals.
    logger.info("Lifespan context manager exiting normally.")


app = FastAPI(
    title="Image Compressor",
    description="Dockerized image compression web application",
    version="0.1.0",
    lifespan=lifespan,
)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Set up Jinja2 templates
templates = Jinja2Templates(directory="templates")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}





@app.get("/")
async def root(request: Request):
    """Root endpoint."""
    return templates.TemplateResponse(request, "index.html")


def get_api_router():
    """Get API router with initialized components."""
    return create_api_router(
        job_manager=job_manager,
        directory_browser=directory_browser,
        progress_tracker=progress_tracker,
    )


# Include API routes
app.include_router(get_api_router())


if __name__ == "__main__":
    import uvicorn
    config = get_config()
    uvicorn.run(app, host=config.host, port=config.port)
