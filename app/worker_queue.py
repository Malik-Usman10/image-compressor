"""Worker Queue for background job processing."""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Optional
from pathlib import Path

from app.models import Job, JobStatus, ImageFile, CompressionResult
from app.state_manager import StateManager
from app.compression_engine import CompressionEngine
from app.output_manager import OutputDirectoryManager

logger = logging.getLogger(__name__)


class Worker:
    """Processes individual image files."""
    
    def __init__(
        self,
        state_manager: StateManager,
        compression_engine: CompressionEngine,
        output_manager: OutputDirectoryManager,
    ):
        """
        Initialize Worker.
        
        Args:
            state_manager: State manager for tracking progress
            compression_engine: Engine for compressing images
            output_manager: Manager for output paths
        """
        self.state_manager = state_manager
        self.compression_engine = compression_engine
        self.output_manager = output_manager
    
    async def process_image(self, job: Job, image_file: ImageFile) -> bool:
        """
        Process single image file.
        
        Args:
            job: Job containing configuration
            image_file: Image file to process
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Generate output path
            output_path = self.output_manager.get_output_file_path(
                image_file.relative_path,
                job.output_directory,
            )
            
            # Ensure parent directories exist
            self.output_manager.ensure_parent_directories_exist(output_path)
            
            # Compress image (run in thread pool since it's CPU-bound)
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                self.compression_engine.compress_image,
                image_file.absolute_path,
                output_path,
                job.config.quality,
            )
            
            # Update state
            await self.state_manager.mark_image_completed(
                job.job_id,
                image_file.relative_path,
                result,
            )
            
            if result.success:
                logger.info(
                    f"Compressed {image_file.relative_path}: "
                    f"{result.input_size} -> {result.output_size} bytes "
                    f"({result.compression_ratio:.2%})"
                )
            else:
                logger.error(
                    f"Failed to compress {image_file.relative_path}: {result.error}"
                )
            
            return result.success
            
        except Exception as e:
            logger.exception(f"Error processing {image_file.relative_path}: {e}")
            
            # Mark as failed
            result = CompressionResult(
                success=False,
                input_size=image_file.size_bytes,
                output_size=0,
                compression_ratio=0.0,
                error=str(e),
            )
            await self.state_manager.mark_image_completed(
                job.job_id,
                image_file.relative_path,
                result,
            )
            
            return False


class WorkerQueue:
    """Manages background processing of compression jobs."""
    
    def __init__(
        self,
        max_workers: int,
        state_manager: StateManager,
        compression_engine: Optional[CompressionEngine] = None,
        output_manager: Optional[OutputDirectoryManager] = None,
    ):
        """
        Initialize worker pool.
        
        Args:
            max_workers: Maximum number of concurrent workers
            state_manager: State manager for tracking progress
            compression_engine: Optional compression engine (creates new if None)
            output_manager: Optional output manager (creates new if None)
        """
        self.max_workers = max_workers
        self.state_manager = state_manager
        self.compression_engine = compression_engine or CompressionEngine()
        self.output_manager = output_manager or OutputDirectoryManager()
        
        self.worker = Worker(
            state_manager=state_manager,
            compression_engine=self.compression_engine,
            output_manager=self.output_manager,
        )
        
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._active_jobs: dict[str, asyncio.Task] = {}
        self._job_semaphore = asyncio.Semaphore(1)  # Ensure jobs run sequentially
        self._shutdown = False
    
    async def enqueue_job(self, job: Job) -> None:
        """
        Add job to processing queue.
        
        Args:
            job: Job to process
        """
        if self._shutdown:
            raise RuntimeError("WorkerQueue is shutting down")
        
        # Create task for processing job
        task = asyncio.create_task(self._process_job(job))
        self._active_jobs[job.job_id] = task
        
        logger.info(f"Enqueued job {job.job_id} with {job.total_images} images")
    
    async def _process_job(self, job: Job) -> None:
        """
        Process single job (internal method).
        
        Args:
            job: Job to process
        """
        async with self._job_semaphore:
            try:
                # Update job status to processing
                await self.state_manager.update_job_status(job.job_id, JobStatus.PROCESSING)
                
                # Get incomplete images
                incomplete_images = await self.state_manager.get_incomplete_images(job.job_id)
                
                logger.info(
                    f"Processing job {job.job_id}: "
                    f"{len(incomplete_images)} images remaining"
                )
                
                # Process images with concurrency control
                semaphore = asyncio.Semaphore(self.max_workers)
                
                async def process_with_semaphore(image: ImageFile):
                    async with semaphore:
                        return await self.worker.process_image(job, image)
                
                # Process all images
                tasks = [process_with_semaphore(img) for img in incomplete_images]
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Count successes and failures
                successes = sum(1 for r in results if r is True)
                failures = len(results) - successes
                
                # Check for completed directories
                await self._mark_completed_directories(job)
                
                # Update job status
                if failures == 0:
                    await self.state_manager.update_job_status(
                        job.job_id,
                        JobStatus.COMPLETED,
                    )
                    logger.info(f"Job {job.job_id} completed successfully")
                else:
                    await self.state_manager.update_job_status(
                        job.job_id,
                        JobStatus.FAILED,
                    )
                    logger.warning(
                        f"Job {job.job_id} completed with {failures} failures"
                    )
                
            except Exception as e:
                logger.exception(f"Error processing job {job.job_id}: {e}")
                await self.state_manager.update_job_status(job.job_id, JobStatus.FAILED)
            
            finally:
                # Remove from active jobs
                self._active_jobs.pop(job.job_id, None)
    
    async def _mark_completed_directories(self, job: Job) -> None:
        """
        Mark directories as completed when all their images are done.
        
        Args:
            job: Job to check
        """
        try:
            # Get all images for the job
            cursor = await self.state_manager.db.execute(
                """
                SELECT relative_path, completed
                FROM images
                WHERE job_id = ?
                """,
                (job.job_id,),
            )
            rows = await cursor.fetchall()
            
            # Group by directory
            directories: dict[str, list[bool]] = {}
            for relative_path, completed in rows:
                dir_path = str(Path(relative_path).parent)
                if dir_path == ".":
                    dir_path = ""
                
                if dir_path not in directories:
                    directories[dir_path] = []
                directories[dir_path].append(bool(completed))
            
            # Mark completed directories
            for dir_path, completions in directories.items():
                if all(completions):
                    full_dir_path = str(Path(job.config.parent_directory) / dir_path)
                    await self.state_manager.mark_directory_completed(
                        job.job_id,
                        full_dir_path,
                    )
                    logger.info(f"Marked directory as completed: {full_dir_path}")
        
        except Exception as e:
            logger.exception(f"Error marking completed directories: {e}")
    
    def is_job_active(self, job_id: str) -> bool:
        """
        Check if job is currently being processed.
        
        Args:
            job_id: Job identifier
            
        Returns:
            True if job is active
        """
        return job_id in self._active_jobs
    
    async def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a running job.
        
        Args:
            job_id: Job identifier
            
        Returns:
            True if job was cancelled
        """
        if job_id not in self._active_jobs:
            return False
        
        task = self._active_jobs[job_id]
        task.cancel()
        
        try:
            await task
        except asyncio.CancelledError:
            pass
        
        await self.state_manager.update_job_status(job_id, JobStatus.CANCELLED)
        logger.info(f"Cancelled job {job_id}")
        
        return True
    
    async def shutdown(self, wait: bool = True) -> None:
        """
        Gracefully shutdown worker pool.
        
        Args:
            wait: Whether to wait for active jobs to complete
        """
        self._shutdown = True
        
        if wait and self._active_jobs:
            logger.info(f"Waiting for {len(self._active_jobs)} active jobs to complete")
            await asyncio.gather(*self._active_jobs.values(), return_exceptions=True)
        else:
            # Cancel all active jobs
            for job_id in list(self._active_jobs.keys()):
                await self.cancel_job(job_id)
        
        self._executor.shutdown(wait=wait)
        logger.info("WorkerQueue shutdown complete")
    
    def get_active_job_count(self) -> int:
        """
        Get number of active jobs.
        
        Returns:
            Number of jobs currently being processed
        """
        return len(self._active_jobs)
