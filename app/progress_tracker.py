"""Progress Tracker for monitoring job progress."""

import time
from datetime import datetime, timedelta
from typing import Optional

from app.models import JobProgress, CompletedDirectory
from app.state_manager import StateManager


class ProgressTracker:
    """Tracks and reports compression job progress."""
    
    def __init__(self, state_manager: StateManager):
        """
        Initialize ProgressTracker.
        
        Args:
            state_manager: State manager for accessing job data
        """
        self.state_manager = state_manager
        self._job_start_times: dict[str, float] = {}
        self._last_processed_counts: dict[str, int] = {}
    
    async def get_progress(self, job_id: str) -> Optional[JobProgress]:
        """
        Get current progress for job.
        
        Args:
            job_id: Job identifier
            
        Returns:
            ProgressInfo object or None if job not found
        """
        # Get basic progress from state manager
        progress = await self.state_manager.get_job_progress(job_id)
        
        if not progress:
            return None
        
        # Calculate processing rate
        processing_rate = await self._calculate_processing_rate(job_id, progress)
        progress.processing_rate = processing_rate
        
        # Estimate completion time
        estimated_completion = self._estimate_completion(progress, processing_rate)
        progress.estimated_completion = estimated_completion
        
        return progress
    
    async def _calculate_processing_rate(
        self,
        job_id: str,
        progress: JobProgress,
    ) -> float:
        """
        Calculate processing rate in images per second.
        
        Args:
            job_id: Job identifier
            progress: Current progress info
            
        Returns:
            Processing rate (images/second)
        """
        current_time = time.time()
        processed_count = progress.processed_images
        
        # Initialize tracking if first time
        if job_id not in self._job_start_times:
            self._job_start_times[job_id] = current_time
            self._last_processed_counts[job_id] = 0
            return 0.0
        
        # Calculate elapsed time
        start_time = self._job_start_times[job_id]
        elapsed_time = current_time - start_time
        
        if elapsed_time < 1.0:
            # Not enough time to calculate rate
            return 0.0
        
        # Calculate rate
        rate = processed_count / elapsed_time
        
        return round(rate, 2)
    
    def _estimate_completion(
        self,
        progress: JobProgress,
        processing_rate: float,
    ) -> Optional[datetime]:
        """
        Estimate completion time based on current rate.
        
        Args:
            progress: Current progress info
            processing_rate: Current processing rate
            
        Returns:
            Estimated completion datetime or None if cannot estimate
        """
        if processing_rate <= 0:
            return None
        
        remaining_images = progress.total_images - progress.processed_images
        
        if remaining_images <= 0:
            return datetime.now()
        
        # Calculate estimated seconds remaining
        seconds_remaining = remaining_images / processing_rate
        
        # Add to current time
        estimated_completion = datetime.now() + timedelta(seconds=seconds_remaining)
        
        return estimated_completion
    
    async def get_completed_directories(
        self,
        job_id: str,
    ) -> list[CompletedDirectory]:
        """
        Get list of directories safe to delete.
        
        Args:
            job_id: Job identifier
            
        Returns:
            List of completed directories with statistics
        """
        # Get job info
        job = await self.state_manager.get_job(job_id)
        if not job:
            return []
        
        # Get completed directory paths
        completed_paths = await self.state_manager.get_completed_directories(job_id)
        
        # Build CompletedDirectory objects with statistics
        completed_dirs = []
        
        for dir_path in completed_paths:
            # Get images in this directory
            cursor = await self.state_manager.db.execute(
                """
                SELECT COUNT(*), SUM(size_bytes), SUM(output_size_bytes)
                FROM images
                WHERE job_id = ? AND absolute_path LIKE ? AND completed = TRUE
                """,
                (job_id, f"{dir_path}%"),
            )
            
            row = await cursor.fetchone()
            image_count = row[0] or 0
            input_size = row[1] or 0
            output_size = row[2] or 0
            space_saved = input_size - output_size
            
            # Get completion time
            cursor = await self.state_manager.db.execute(
                """
                SELECT completed_at
                FROM completed_directories
                WHERE job_id = ? AND directory_path = ?
                """,
                (job_id, dir_path),
            )
            
            row = await cursor.fetchone()
            completed_at = datetime.fromisoformat(row[0]) if row else datetime.now()
            
            # Determine output path
            output_path = dir_path.replace(
                job.config.parent_directory,
                job.output_directory,
            )
            
            completed_dir = CompletedDirectory(
                original_path=dir_path,
                output_path=output_path,
                image_count=image_count,
                space_saved_bytes=space_saved,
                completed_at=completed_at,
            )
            
            completed_dirs.append(completed_dir)
        
        return completed_dirs
    
    def reset_job_tracking(self, job_id: str) -> None:
        """
        Reset tracking data for a job.
        
        Args:
            job_id: Job identifier
        """
        self._job_start_times.pop(job_id, None)
        self._last_processed_counts.pop(job_id, None)
