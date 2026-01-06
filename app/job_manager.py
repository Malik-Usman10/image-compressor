"""Job Manager for coordinating compression jobs."""

import uuid
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.models import Job, JobConfig, JobStatus
from app.state_manager import StateManager
from app.scanner import DirectoryScanner
from app.output_manager import OutputDirectoryManager
from app.worker_queue import WorkerQueue

logger = logging.getLogger(__name__)


class JobManager:
    """Manages compression jobs lifecycle."""
    
    def __init__(
        self,
        state_manager: StateManager,
        worker_queue: WorkerQueue,
        scanner: Optional[DirectoryScanner] = None,
        output_manager: Optional[OutputDirectoryManager] = None,
        base_data_dir: str = "data",
    ):
        """
        Initialize JobManager.
        
        Args:
            state_manager: State manager for persistence
            worker_queue: Worker queue for background processing
            scanner: Optional directory scanner (creates new if None)
            output_manager: Optional output manager (creates new if None)
            base_data_dir: Base directory for application data
        """
        self.state_manager = state_manager
        self.worker_queue = worker_queue
        self.scanner = scanner or DirectoryScanner()
        self.output_manager = output_manager or OutputDirectoryManager(base_data_dir=base_data_dir)
    
    async def create_job(self, config: JobConfig) -> Job:
        """
        Create new compression job with configuration.
        
        Args:
            config: Job configuration
            
        Returns:
            Created job
            
        Raises:
            ValueError: If configuration is invalid
        """
        # Validate configuration
        is_valid, error = config.validate()
        if not is_valid:
            raise ValueError(f"Invalid job configuration: {error}")
        
        # Generate unique job ID
        job_id = str(uuid.uuid4())

        # Generate or use provided output directory path
        if config.output_directory:
            output_path = Path(config.output_directory).resolve()
            output_directory = str(output_path)
            
            # Verify we can create or write to the custom directory
            try:
                # If it doesn't exist, try to create it
                if not output_path.exists():
                    output_path.mkdir(parents=True, exist_ok=True)
                
                # Verify write access
                test_file = output_path / ".compress_test"
                try:
                    test_file.touch()
                    test_file.unlink()
                except (PermissionError, OSError):
                    raise ValueError(f"Permission denied: Cannot write to custom output directory '{output_directory}'")
                
            except PermissionError:
                raise ValueError(f"Permission denied: Cannot create or access custom output directory '{output_directory}'")
            except Exception as e:
                raise ValueError(f"Invalid custom output directory '{output_directory}': {str(e)}")
        else:
            output_directory = self.output_manager.generate_output_path(
                config.parent_directory,
                config.output_suffix,
            )
        
        # Validate output path doesn't overlap with input
        is_valid, error = self.output_manager.validate_output_path(
            config.parent_directory,
            output_directory,
        )
        if not is_valid:
            raise ValueError(f"Invalid output path: {error}")
        
        # Create job object
        job = Job(
            job_id=job_id,
            config=config,
            status=JobStatus.CREATED,
            created_at=datetime.now(),
            started_at=None,
            completed_at=None,
            total_images=0,
            processed_images=0,
            output_directory=output_directory,
            errors=[],
        )
        
        logger.info(
            f"Created job {job_id} for directory {config.parent_directory}"
        )
        
        # Scan directory for images
        await self._scan_and_initialize_job(job)
        
        # Enqueue job for processing
        await self.worker_queue.enqueue_job(job)
        
        return job
    
    async def _scan_and_initialize_job(self, job: Job) -> None:
        """
        Scan directory and initialize job state.
        
        Args:
            job: Job to initialize
        """
        # Update status to scanning
        job.status = JobStatus.SCANNING
        
        # Scan directory
        scan_result = self.scanner.scan_directory(job.config.parent_directory)
        
        # Update job with scan results
        job.total_images = scan_result.total_images
        job.errors = scan_result.errors
        
        if scan_result.total_images == 0:
            logger.warning(
                f"No images found in {job.config.parent_directory}"
            )
            job.status = JobStatus.COMPLETED
        else:
            logger.info(
                f"Found {scan_result.total_images} images in "
                f"{job.config.parent_directory}"
            )
            job.status = JobStatus.QUEUED
        
        # Create job state in database
        await self.state_manager.create_job_state(job, scan_result)
    
    async def get_job(self, job_id: str) -> Optional[Job]:
        """
        Retrieve job by ID.
        
        Args:
            job_id: Job identifier
            
        Returns:
            Job object or None if not found
        """
        return await self.state_manager.get_job(job_id)
    
    async def list_jobs(self, status: Optional[JobStatus] = None) -> list[Job]:
        """
        List all jobs, optionally filtered by status.
        
        Args:
            status: Optional status filter
            
        Returns:
            List of jobs
        """
        return await self.state_manager.list_jobs(status)
    
    async def cancel_job(self, job_id: str) -> bool:
        """
        Cancel running job.
        
        Args:
            job_id: Job identifier
            
        Returns:
            True if job was cancelled, False if not found or not running
        """
        # Check if job exists
        job = await self.get_job(job_id)
        if not job:
            logger.warning(f"Cannot cancel job {job_id}: not found")
            return False
        
        # Check if job is in a cancellable state
        if job.status not in [JobStatus.QUEUED, JobStatus.PROCESSING]:
            logger.warning(
                f"Cannot cancel job {job_id}: status is {job.status.value}"
            )
            return False
        
        # Cancel in worker queue
        if self.worker_queue.is_job_active(job_id):
            await self.worker_queue.cancel_job(job_id)
            logger.info(f"Cancelled job {job_id}")
            return True
        else:
            # Job not active, just update status
            await self.state_manager.update_job_status(job_id, JobStatus.CANCELLED)
            logger.info(f"Marked job {job_id} as cancelled")
            return True
    
    async def resume_jobs(self) -> list[Job]:
        """
        Resume incomplete jobs from persistent state.
        
        Called on application startup to resume interrupted jobs.
        
        Returns:
            List of resumed jobs
        """
        # Get all incomplete jobs
        incomplete_statuses = [
            JobStatus.CREATED,
            JobStatus.SCANNING,
            JobStatus.QUEUED,
            JobStatus.PROCESSING,
        ]
        
        resumed_jobs = []
        
        for status in incomplete_statuses:
            jobs = await self.list_jobs(status)
            
            for job in jobs:
                logger.info(
                    f"Resuming job {job.job_id} from status {job.status.value}"
                )
                
                # Reset status to queued
                job.status = JobStatus.QUEUED
                await self.state_manager.update_job_status(
                    job.job_id,
                    JobStatus.QUEUED,
                )
                
                # Re-enqueue job
                await self.worker_queue.enqueue_job(job)
                resumed_jobs.append(job)
        
        if resumed_jobs:
            logger.info(f"Resumed {len(resumed_jobs)} incomplete jobs")
        else:
            logger.info("No incomplete jobs to resume")
        
        return resumed_jobs
    
    async def get_job_statistics(self) -> dict:
        """
        Get overall job statistics.
        
        Returns:
            Dictionary with job counts by status
        """
        all_jobs = await self.list_jobs()
        
        stats = {
            "total": len(all_jobs),
            "by_status": {},
        }
        
        for status in JobStatus:
            count = sum(1 for job in all_jobs if job.status == status)
            stats["by_status"][status.value] = count
        
        return stats
