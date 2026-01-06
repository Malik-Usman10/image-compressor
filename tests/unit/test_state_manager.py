"""Unit tests for StateManager."""

import pytest
import aiosqlite
from datetime import datetime
from pathlib import Path
import tempfile
import os

from app.database import init_database
from app.state_manager import StateManager
from app.models import (
    Job,
    JobConfig,
    JobStatus,
    ImageFile,
    ScanResult,
    CompressionResult,
)


@pytest.fixture
async def temp_db():
    """Create a temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test.db")
        db = await init_database(db_path)
        yield db
        await db.close()


@pytest.fixture
async def state_manager(temp_db):
    """Create a StateManager instance with temp database."""
    return StateManager(temp_db)


@pytest.mark.asyncio
async def test_create_job_state(state_manager):
    """Test creating job state."""
    job = Job(
        job_id="test-job-1",
        config=JobConfig(parent_directory="/test/path", quality=90),
        status=JobStatus.CREATED,
        created_at=datetime.now(),
        started_at=None,
        completed_at=None,
        total_images=2,
        processed_images=0,
        output_directory="/test/path_compressed",
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=2,
        image_files=[
            ImageFile(
                absolute_path="/test/path/img1.jpg",
                relative_path="img1.jpg",
                size_bytes=1000,
                extension="jpg",
            ),
            ImageFile(
                absolute_path="/test/path/img2.png",
                relative_path="img2.png",
                size_bytes=2000,
                extension="png",
            ),
        ],
        total_size_bytes=3000,
        errors=[],
    )
    
    await state_manager.create_job_state(job, scan_result)
    
    # Verify job was created
    retrieved_job = await state_manager.get_job("test-job-1")
    assert retrieved_job is not None
    assert retrieved_job.job_id == "test-job-1"
    assert retrieved_job.total_images == 2
    assert retrieved_job.processed_images == 0


@pytest.mark.asyncio
async def test_mark_image_completed(state_manager):
    """Test marking an image as completed."""
    job = Job(
        job_id="test-job-2",
        config=JobConfig(parent_directory="/test/path", quality=90),
        status=JobStatus.PROCESSING,
        created_at=datetime.now(),
        started_at=datetime.now(),
        completed_at=None,
        total_images=1,
        processed_images=0,
        output_directory="/test/path_compressed",
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=1,
        image_files=[
            ImageFile(
                absolute_path="/test/path/img1.jpg",
                relative_path="img1.jpg",
                size_bytes=1000,
                extension="jpg",
            ),
        ],
        total_size_bytes=1000,
        errors=[],
    )
    
    await state_manager.create_job_state(job, scan_result)
    
    # Mark image as completed
    result = CompressionResult(
        success=True,
        input_size=1000,
        output_size=800,
        compression_ratio=0.8,
        error=None,
    )
    
    await state_manager.mark_image_completed("test-job-2", "img1.jpg", result)
    
    # Verify processed count increased
    updated_job = await state_manager.get_job("test-job-2")
    assert updated_job.processed_images == 1
    
    # Verify no incomplete images remain
    incomplete = await state_manager.get_incomplete_images("test-job-2")
    assert len(incomplete) == 0


@pytest.mark.asyncio
async def test_get_incomplete_images(state_manager):
    """Test getting incomplete images."""
    job = Job(
        job_id="test-job-3",
        config=JobConfig(parent_directory="/test/path", quality=90),
        status=JobStatus.PROCESSING,
        created_at=datetime.now(),
        started_at=datetime.now(),
        completed_at=None,
        total_images=3,
        processed_images=0,
        output_directory="/test/path_compressed",
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=3,
        image_files=[
            ImageFile(
                absolute_path="/test/path/img1.jpg",
                relative_path="img1.jpg",
                size_bytes=1000,
                extension="jpg",
            ),
            ImageFile(
                absolute_path="/test/path/img2.jpg",
                relative_path="img2.jpg",
                size_bytes=1000,
                extension="jpg",
            ),
            ImageFile(
                absolute_path="/test/path/img3.jpg",
                relative_path="img3.jpg",
                size_bytes=1000,
                extension="jpg",
            ),
        ],
        total_size_bytes=3000,
        errors=[],
    )
    
    await state_manager.create_job_state(job, scan_result)
    
    # Initially all images are incomplete
    incomplete = await state_manager.get_incomplete_images("test-job-3")
    assert len(incomplete) == 3
    
    # Mark one as completed
    result = CompressionResult(
        success=True,
        input_size=1000,
        output_size=800,
        compression_ratio=0.8,
        error=None,
    )
    await state_manager.mark_image_completed("test-job-3", "img1.jpg", result)
    
    # Now only 2 should be incomplete
    incomplete = await state_manager.get_incomplete_images("test-job-3")
    assert len(incomplete) == 2
    assert all(img.relative_path != "img1.jpg" for img in incomplete)


@pytest.mark.asyncio
async def test_mark_directory_completed(state_manager):
    """Test marking a directory as completed."""
    job = Job(
        job_id="test-job-4",
        config=JobConfig(parent_directory="/test/path", quality=90),
        status=JobStatus.PROCESSING,
        created_at=datetime.now(),
        started_at=datetime.now(),
        completed_at=None,
        total_images=1,
        processed_images=0,
        output_directory="/test/path_compressed",
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=1,
        image_files=[
            ImageFile(
                absolute_path="/test/path/subdir/img1.jpg",
                relative_path="subdir/img1.jpg",
                size_bytes=1000,
                extension="jpg",
            ),
        ],
        total_size_bytes=1000,
        errors=[],
    )
    
    await state_manager.create_job_state(job, scan_result)
    
    # Mark directory as completed
    await state_manager.mark_directory_completed("test-job-4", "/test/path/subdir")
    
    # Verify directory is in completed list
    completed_dirs = await state_manager.get_completed_directories("test-job-4")
    assert len(completed_dirs) == 1
    assert completed_dirs[0] == "/test/path/subdir"


@pytest.mark.asyncio
async def test_get_job_progress(state_manager):
    """Test getting job progress."""
    job = Job(
        job_id="test-job-5",
        config=JobConfig(parent_directory="/test/path", quality=90),
        status=JobStatus.PROCESSING,
        created_at=datetime.now(),
        started_at=datetime.now(),
        completed_at=None,
        total_images=10,
        processed_images=0,
        output_directory="/test/path_compressed",
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=10,
        image_files=[
            ImageFile(
                absolute_path=f"/test/path/img{i}.jpg",
                relative_path=f"img{i}.jpg",
                size_bytes=1000,
                extension="jpg",
            )
            for i in range(10)
        ],
        total_size_bytes=10000,
        errors=[],
    )
    
    await state_manager.create_job_state(job, scan_result)
    
    # Get initial progress
    progress = await state_manager.get_job_progress("test-job-5")
    assert progress is not None
    assert progress.total_images == 10
    assert progress.processed_images == 0
    assert progress.percentage == 0.0
    
    # Mark some images as completed
    result = CompressionResult(
        success=True,
        input_size=1000,
        output_size=800,
        compression_ratio=0.8,
        error=None,
    )
    
    for i in range(5):
        await state_manager.mark_image_completed("test-job-5", f"img{i}.jpg", result)
    
    # Get updated progress
    progress = await state_manager.get_job_progress("test-job-5")
    assert progress.processed_images == 5
    assert progress.percentage == 50.0


@pytest.mark.asyncio
async def test_list_jobs(state_manager):
    """Test listing jobs."""
    # Create multiple jobs
    for i in range(3):
        job = Job(
            job_id=f"test-job-{i}",
            config=JobConfig(parent_directory=f"/test/path{i}", quality=90),
            status=JobStatus.CREATED if i == 0 else JobStatus.PROCESSING,
            created_at=datetime.now(),
            started_at=None,
            completed_at=None,
            total_images=1,
            processed_images=0,
            output_directory=f"/test/path{i}_compressed",
            errors=[],
        )
        
        scan_result = ScanResult(
            total_images=1,
            image_files=[
                ImageFile(
                    absolute_path=f"/test/path{i}/img.jpg",
                    relative_path="img.jpg",
                    size_bytes=1000,
                    extension="jpg",
                ),
            ],
            total_size_bytes=1000,
            errors=[],
        )
        
        await state_manager.create_job_state(job, scan_result)
    
    # List all jobs
    all_jobs = await state_manager.list_jobs()
    assert len(all_jobs) == 3
    
    # List only PROCESSING jobs
    processing_jobs = await state_manager.list_jobs(JobStatus.PROCESSING)
    assert len(processing_jobs) == 2
    
    # List only CREATED jobs
    created_jobs = await state_manager.list_jobs(JobStatus.CREATED)
    assert len(created_jobs) == 1
