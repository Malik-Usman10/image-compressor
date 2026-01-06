from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from typing import Optional

from app.models import JobStatus, JobConfig
from app.job_manager import JobManager
from app.directory_browser import DirectoryBrowser
from app.progress_tracker import ProgressTracker


# Pydantic models for request/response validation
class PathValidationRequest(BaseModel):
    """Request model for path validation."""
    path: str = Field(..., description="Filesystem path to validate")


class PathValidationResponse(BaseModel):
    """Response model for path validation."""
    is_valid: bool
    error: Optional[str] = None


class BrowseRequest(BaseModel):
    """Request model for directory browsing."""
    path: str = Field(..., description="Directory path to browse")


class DirectoryEntryResponse(BaseModel):
    """Response model for directory entry."""
    name: str
    path: str
    is_directory: bool
    size: int
    is_accessible: bool


class JobCreateRequest(BaseModel):
    """Request model for creating a job."""
    parent_directory: str = Field(..., description="Directory to compress")
    quality: int = Field(90, ge=1, le=100, description="Compression quality (1-100)")
    output_suffix: str = Field("_compressed", description="Output directory suffix")
    output_directory: Optional[str] = Field(None, description="Custom output directory path")


class JobResponse(BaseModel):
    """Response model for job information."""
    job_id: str
    parent_directory: str
    output_directory: str
    quality: int
    status: str
    total_images: int
    processed_images: int
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None


class ProgressResponse(BaseModel):
    """Response model for job progress."""
    job_id: str
    total_images: int
    processed_images: int
    percentage: float
    completed_directories: list[str]
    current_file: Optional[str] = None
    processing_rate: float
    estimated_completion: Optional[str] = None


class CompletedDirectoryResponse(BaseModel):
    """Response model for completed directory."""
    original_path: str
    output_path: str
    image_count: int
    space_saved_bytes: int
    completed_at: str


class ErrorResponse(BaseModel):
    """Response model for errors."""
    error: str
    detail: Optional[str] = None


def create_api_router(
    job_manager: Optional[JobManager] = None,
    directory_browser: Optional[DirectoryBrowser] = None,
    progress_tracker: Optional[ProgressTracker] = None,
) -> APIRouter:
    """
    Create API router with all endpoints.
    
    Args:
        job_manager: Job manager instance
        directory_browser: Directory browser instance
        progress_tracker: Progress tracker instance
        
    Returns:
        Configured API router
    """
    router = APIRouter()
    
    # Dependencies to get components from app state or arguments
    async def get_jm(request: Request):
        mgr = job_manager or getattr(request.app.state, "job_manager", None)
        if mgr is None:
            raise HTTPException(status_code=503, detail="Job manager not initialized")
        return mgr
        
    async def get_db(request: Request):
        browser = directory_browser or getattr(request.app.state, "directory_browser", None)
        if browser is None:
            raise HTTPException(status_code=503, detail="Directory browser not initialized")
        return browser
        
    async def get_pt(request: Request):
        tracker = progress_tracker or getattr(request.app.state, "progress_tracker", None)
        if tracker is None:
            raise HTTPException(status_code=503, detail="Progress tracker not initialized")
        return tracker

    @router.post("/api/validate-path", response_model=PathValidationResponse)
    async def validate_path(
        request: PathValidationRequest,
        browser: DirectoryBrowser = Depends(get_db)
    ):
        """Validate a filesystem path."""
        is_valid, error = browser.validate_path(request.path)
        return PathValidationResponse(is_valid=is_valid, error=error if not is_valid else None)
    
    @router.get("/api/browse", response_model=list[DirectoryEntryResponse])
    async def browse_directory(
        path: str,
        browser: DirectoryBrowser = Depends(get_db)
    ):
        """List directory contents."""
        entries = browser.list_directory(path)
        return [
            DirectoryEntryResponse(
                name=e.name,
                path=e.path,
                is_directory=e.is_directory,
                size=e.size,
                is_accessible=e.is_accessible,
            )
            for e in entries
        ]
    
    @router.post("/api/jobs", response_model=JobResponse)
    async def create_job(
        request: JobCreateRequest,
        jm: JobManager = Depends(get_jm)
    ):
        """Create a new compression job."""
        try:
            config = JobConfig(
                parent_directory=request.parent_directory,
                quality=request.quality,
                output_suffix=request.output_suffix,
                output_directory=request.output_directory,
            )
            
            job = await jm.create_job(config)
            
            return JobResponse(
                job_id=job.job_id,
                parent_directory=job.config.parent_directory,
                output_directory=job.output_directory,
                quality=job.config.quality,
                status=job.status.value,
                total_images=job.total_images,
                processed_images=job.processed_images,
                created_at=job.created_at.isoformat(),
                started_at=job.started_at.isoformat() if job.started_at else None,
                completed_at=job.completed_at.isoformat() if job.completed_at else None,
            )
        
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to create job: {str(e)}")
    
    @router.get("/api/jobs", response_model=list[JobResponse])
    async def list_jobs(
        status: Optional[str] = None,
        jm: JobManager = Depends(get_jm)
    ):
        """List all jobs, optionally filtered by status."""
        try:
            job_status = JobStatus(status) if status else None
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}")
        
        jobs = await jm.list_jobs(job_status)
        
        return [
            JobResponse(
                job_id=job.job_id,
                parent_directory=job.config.parent_directory,
                output_directory=job.output_directory,
                quality=job.config.quality,
                status=job.status.value,
                total_images=job.total_images,
                processed_images=job.processed_images,
                created_at=job.created_at.isoformat(),
                started_at=job.started_at.isoformat() if job.started_at else None,
                completed_at=job.completed_at.isoformat() if job.completed_at else None,
            )
            for job in jobs
        ]
    
    @router.get("/api/jobs/{job_id}", response_model=JobResponse)
    async def get_job(
        job_id: str,
        jm: JobManager = Depends(get_jm)
    ):
        """Get job details by ID."""
        job = await jm.get_job(job_id)
        
        if not job:
            raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
        
        return JobResponse(
            job_id=job.job_id,
            parent_directory=job.config.parent_directory,
            output_directory=job.output_directory,
            quality=job.config.quality,
            status=job.status.value,
            total_images=job.total_images,
            processed_images=job.processed_images,
            created_at=job.created_at.isoformat(),
            started_at=job.started_at.isoformat() if job.started_at else None,
            completed_at=job.completed_at.isoformat() if job.completed_at else None,
        )
    
    @router.delete("/api/jobs/{job_id}")
    async def cancel_job(
        job_id: str,
        jm: JobManager = Depends(get_jm)
    ):
        """Cancel a running job."""
        success = await jm.cancel_job(job_id)
        
        if not success:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot cancel job {job_id}: not found or not in cancellable state"
            )
        
        return {"message": f"Job {job_id} cancelled successfully"}
    
    @router.get("/api/jobs/{job_id}/progress", response_model=ProgressResponse)
    async def get_job_progress(
        job_id: str,
        tracker: ProgressTracker = Depends(get_pt)
    ):
        """Get current progress for a job."""
        progress = await tracker.get_progress(job_id)
        
        if not progress:
            raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
        
        return ProgressResponse(
            job_id=progress.job_id,
            total_images=progress.total_images,
            processed_images=progress.processed_images,
            percentage=progress.percentage,
            completed_directories=progress.completed_directories,
            current_file=progress.current_file,
            processing_rate=progress.processing_rate,
            estimated_completion=progress.estimated_completion.isoformat() if progress.estimated_completion else None,
        )
    
    @router.get("/api/jobs/{job_id}/completed", response_model=list[CompletedDirectoryResponse])
    async def get_completed_directories(
        job_id: str,
        tracker: ProgressTracker = Depends(get_pt)
    ):
        """Get list of completed directories for a job."""
        completed = await tracker.get_completed_directories(job_id)
        
        return [
            CompletedDirectoryResponse(
                original_path=d.original_path,
                output_path=d.output_path,
                image_count=d.image_count,
                space_saved_bytes=d.space_saved_bytes,
                completed_at=d.completed_at.isoformat(),
            )
            for d in completed
        ]
    
    return router

