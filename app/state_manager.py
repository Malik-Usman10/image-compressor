"""State Manager for persistent job state."""

import aiosqlite
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.models import (
    Job,
    JobConfig,
    JobStatus,
    ImageFile,
    ScanResult,
    CompressionResult,
    JobProgress,
)


class StateManager:
    """Manages persistent state for compression jobs using SQLite."""
    
    def __init__(self, db: aiosqlite.Connection):
        """
        Initialize StateManager with database connection.
        
        Args:
            db: SQLite database connection
        """
        self.db = db
        self._lock = asyncio.Lock()
    
    async def create_job_state(self, job: Job, scan_result: ScanResult) -> None:
        """
        Initialize persistent state for new job.
        
        Args:
            job: Job object with configuration
            scan_result: Result of directory scanning with discovered images
        """
        async with self._lock:
            try:
                # Insert job record
                await self.db.execute(
                    """
                    INSERT INTO jobs (
                        job_id, parent_directory, output_directory, quality,
                        status, total_images, processed_images, created_at,
                        started_at, completed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        job.job_id,
                        job.config.parent_directory,
                        job.output_directory,
                        job.config.quality,
                        job.status.value,
                        job.total_images,
                        job.processed_images,
                        job.created_at.isoformat(),
                        job.started_at.isoformat() if job.started_at else None,
                        job.completed_at.isoformat() if job.completed_at else None,
                    ),
                )
                
                # Insert all discovered images
                for image_file in scan_result.image_files:
                    await self.db.execute(
                        """
                        INSERT INTO images (
                            job_id, relative_path, absolute_path, size_bytes,
                            extension, completed
                        ) VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            job.job_id,
                            image_file.relative_path,
                            image_file.absolute_path,
                            image_file.size_bytes,
                            image_file.extension,
                            False,
                        ),
                    )
                
                await self.db.commit()
            except Exception:
                await self.db.rollback()
                raise
    
    async def mark_image_completed(
        self,
        job_id: str,
        image_path: str,
        result: CompressionResult,
    ) -> None:
        """
        Mark image as successfully compressed.
        
        Args:
            job_id: Job identifier
            image_path: Relative path of the image
            result: Compression result with statistics
        """
        async with self._lock:
            try:
                # Update image record
                await self.db.execute(
                    """
                    UPDATE images
                    SET completed = ?,
                        completed_at = ?,
                        output_size_bytes = ?,
                        error = ?
                    WHERE job_id = ? AND relative_path = ?
                    """,
                    (
                        result.success,
                        datetime.now().isoformat(),
                        result.output_size if result.success else None,
                        result.error,
                        job_id,
                        image_path,
                    ),
                )
                
                # Update job processed count
                if result.success:
                    await self.db.execute(
                        """
                        UPDATE jobs
                        SET processed_images = processed_images + 1
                        WHERE job_id = ?
                        """,
                        (job_id,),
                    )
                
                await self.db.commit()
            except Exception:
                await self.db.rollback()
                raise
    
    async def mark_directory_completed(
        self,
        job_id: str,
        directory_path: str,
    ) -> None:
        """
        Mark directory as fully processed.
        
        Args:
            job_id: Job identifier
            directory_path: Path to the completed directory
        """
        async with self._lock:
            try:
                await self.db.execute(
                    """
                    INSERT OR IGNORE INTO completed_directories (
                        job_id, directory_path, completed_at
                    ) VALUES (?, ?, ?)
                    """,
                    (job_id, directory_path, datetime.now().isoformat()),
                )
                await self.db.commit()
            except Exception:
                await self.db.rollback()
                raise
    
    async def get_incomplete_images(self, job_id: str) -> list[ImageFile]:
        """
        Get list of images not yet processed.
        
        Args:
            job_id: Job identifier
            
        Returns:
            List of incomplete image files
        """
        cursor = await self.db.execute(
            """
            SELECT relative_path, absolute_path, size_bytes, extension
            FROM images
            WHERE job_id = ? AND completed = FALSE
            ORDER BY relative_path
            """,
            (job_id,),
        )
        
        rows = await cursor.fetchall()
        return [
            ImageFile(
                absolute_path=row[1],
                relative_path=row[0],
                size_bytes=row[2],
                extension=row[3],
            )
            for row in rows
        ]
    
    async def get_completed_directories(self, job_id: str) -> list[str]:
        """
        Get list of fully completed directories.
        
        Args:
            job_id: Job identifier
            
        Returns:
            List of completed directory paths
        """
        cursor = await self.db.execute(
            """
            SELECT directory_path
            FROM completed_directories
            WHERE job_id = ?
            ORDER BY completed_at
            """,
            (job_id,),
        )
        
        rows = await cursor.fetchall()
        return [row[0] for row in rows]
    
    async def get_job_progress(self, job_id: str) -> Optional[JobProgress]:
        """
        Get current job progress statistics.
        
        Args:
            job_id: Job identifier
            
        Returns:
            JobProgress object or None if job not found
        """
        cursor = await self.db.execute(
            """
            SELECT total_images, processed_images
            FROM jobs
            WHERE job_id = ?
            """,
            (job_id,),
        )
        
        row = await cursor.fetchone()
        if not row:
            return None
        
        total_images = row[0]
        processed_images = row[1]
        percentage = (processed_images / total_images * 100) if total_images > 0 else 0
        
        # Get completed directories
        completed_dirs = await self.get_completed_directories(job_id)
        
        # Get current file being processed (most recently updated incomplete image)
        cursor = await self.db.execute(
            """
            SELECT relative_path
            FROM images
            WHERE job_id = ? AND completed = FALSE
            ORDER BY relative_path
            LIMIT 1
            """,
            (job_id,),
        )
        current_row = await cursor.fetchone()
        current_file = current_row[0] if current_row else None
        
        return JobProgress(
            job_id=job_id,
            total_images=total_images,
            processed_images=processed_images,
            percentage=percentage,
            completed_directories=completed_dirs,
            current_file=current_file,
            processing_rate=0.0,  # Will be calculated by ProgressTracker
            estimated_completion=None,  # Will be calculated by ProgressTracker
        )
    
    async def verify_output_exists(self, job_id: str, image_path: str) -> bool:
        """
        Verify compressed output file exists on disk.
        
        Args:
            job_id: Job identifier
            image_path: Relative path of the image
            
        Returns:
            True if output file exists, False otherwise
        """
        # Get job output directory
        cursor = await self.db.execute(
            """
            SELECT output_directory
            FROM jobs
            WHERE job_id = ?
            """,
            (job_id,),
        )
        
        row = await cursor.fetchone()
        if not row:
            return False
        
        output_directory = row[0]
        output_path = Path(output_directory) / image_path
        
        return output_path.exists()
    
    async def get_job(self, job_id: str) -> Optional[Job]:
        """
        Get job by ID.
        
        Args:
            job_id: Job identifier
            
        Returns:
            Job object or None if not found
        """
        cursor = await self.db.execute(
            """
            SELECT job_id, parent_directory, output_directory, quality,
                   status, total_images, processed_images, created_at,
                   started_at, completed_at
            FROM jobs
            WHERE job_id = ?
            """,
            (job_id,),
        )
        
        row = await cursor.fetchone()
        if not row:
            return None
        
        return Job(
            job_id=row[0],
            config=JobConfig(
                parent_directory=row[1],
                quality=row[3],
            ),
            status=JobStatus(row[4]),
            created_at=datetime.fromisoformat(row[7]),
            started_at=datetime.fromisoformat(row[8]) if row[8] else None,
            completed_at=datetime.fromisoformat(row[9]) if row[9] else None,
            total_images=row[5],
            processed_images=row[6],
            output_directory=row[2],
            errors=[],
        )
    
    async def update_job_status(self, job_id: str, status: JobStatus) -> None:
        """
        Update job status.
        
        Args:
            job_id: Job identifier
            status: New job status
        """
        async with self._lock:
            try:
                await self.db.execute(
                    """
                    UPDATE jobs
                    SET status = ?
                    WHERE job_id = ?
                    """,
                    (status.value, job_id),
                )
                await self.db.commit()
            except Exception:
                await self.db.rollback()
                raise
    
    async def list_jobs(self, status: Optional[JobStatus] = None) -> list[Job]:
        """
        List all jobs, optionally filtered by status.
        
        Args:
            status: Optional status filter
            
        Returns:
            List of Job objects
        """
        if status:
            cursor = await self.db.execute(
                """
                SELECT job_id, parent_directory, output_directory, quality,
                       status, total_images, processed_images, created_at,
                       started_at, completed_at
                FROM jobs
                WHERE status = ?
                ORDER BY created_at DESC
                """,
                (status.value,),
            )
        else:
            cursor = await self.db.execute(
                """
                SELECT job_id, parent_directory, output_directory, quality,
                       status, total_images, processed_images, created_at,
                       started_at, completed_at
                FROM jobs
                ORDER BY created_at DESC
                """,
            )
        
        rows = await cursor.fetchall()
        return [
            Job(
                job_id=row[0],
                config=JobConfig(
                    parent_directory=row[1],
                    quality=row[3],
                ),
                status=JobStatus(row[4]),
                created_at=datetime.fromisoformat(row[7]),
                started_at=datetime.fromisoformat(row[8]) if row[8] else None,
                completed_at=datetime.fromisoformat(row[9]) if row[9] else None,
                total_images=row[5],
                processed_images=row[6],
                output_directory=row[2],
                errors=[],
            )
            for row in rows
        ]
