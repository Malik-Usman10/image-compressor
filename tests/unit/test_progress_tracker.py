"""Unit tests for ProgressTracker."""

import pytest
import asyncio
import tempfile
import os
from datetime import datetime

from app.database import init_database
from app.state_manager import StateManager
from app.progress_tracker import ProgressTracker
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
    """Create a StateManager instance."""
    return StateManager(temp_db)


@pytest.fixture
def progress_tracker(state_manager):
    """Create a ProgressTracker instance."""
    return ProgressTracker(state_manager)


@pytest.mark.asyncio
async def test_get_progress_basic(progress_tracker, state_manager):
    """Test getting basic progress information."""
    # Create a job
    job = Job(
        job_id="test-job",
        config=JobConfig(parent_directory="/test", quality=90),
        status=JobStatus.PROCESSING,
        created_at=datetime.now(),
        started_at=datetime.now(),
        completed_at=None,
        total_images=10,
        processed_images=0,
        output_directory="/test_out",
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=10,
        image_files=[
            ImageFile(
                absolute_path=f"/test/img{i}.jpg",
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
    
    # Get progress
    progress = await progress_tracker.get_progress("test-job")
    
    assert progress is not None
    assert progress.job_id == "test-job"
    assert progress.total_images == 10
    assert progress.processed_images == 0
    assert progress.percentage == 0.0


@pytest.mark.asyncio
async def test_get_progress_with_completion(progress_tracker, state_manager):
    """Test progress with some images completed."""
    # Create a job
    job = Job(
        job_id="test-job",
        config=JobConfig(parent_directory="/test", quality=90),
        status=JobStatus.PROCESSING,
        created_at=datetime.now(),
        started_at=datetime.now(),
        completed_at=None,
        total_images=10,
        processed_images=0,
        output_directory="/test_out",
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=10,
        image_files=[
            ImageFile(
                absolute_path=f"/test/img{i}.jpg",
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
    
    # Mark some images as completed
    result = CompressionResult(
        success=True,
        input_size=1000,
        output_size=800,
        compression_ratio=0.8,
        error=None,
    )
    
    for i in range(5):
        await state_manager.mark_image_completed("test-job", f"img{i}.jpg", result)
    
    # Get progress
    progress = await progress_tracker.get_progress("test-job")
    
    assert progress.processed_images == 5
    assert progress.percentage == 50.0


@pytest.mark.asyncio
async def test_get_progress_nonexistent_job(progress_tracker):
    """Test getting progress for non-existent job."""
    progress = await progress_tracker.get_progress("nonexistent")
    assert progress is None


@pytest.mark.asyncio
async def test_processing_rate_calculation(progress_tracker, state_manager):
    """Test processing rate calculation."""
    # Create a job
    job = Job(
        job_id="test-job",
        config=JobConfig(parent_directory="/test", quality=90),
        status=JobStatus.PROCESSING,
        created_at=datetime.now(),
        started_at=datetime.now(),
        completed_at=None,
        total_images=10,
        processed_images=0,
        output_directory="/test_out",
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=10,
        image_files=[
            ImageFile(
                absolute_path=f"/test/img{i}.jpg",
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
    
    # Get initial progress (rate should be 0)
    progress1 = await progress_tracker.get_progress("test-job")
    assert progress1.processing_rate == 0.0
    
    # Mark some images as completed
    result = CompressionResult(
        success=True,
        input_size=1000,
        output_size=800,
        compression_ratio=0.8,
        error=None,
    )
    
    for i in range(5):
        await state_manager.mark_image_completed("test-job", f"img{i}.jpg", result)
    
    # Wait a bit
    await asyncio.sleep(1.5)
    
    # Get progress again (should have a rate now)
    progress2 = await progress_tracker.get_progress("test-job")
    assert progress2.processing_rate > 0.0


@pytest.mark.asyncio
async def test_estimated_completion(progress_tracker, state_manager):
    """Test estimated completion time calculation."""
    # Create a job
    job = Job(
        job_id="test-job",
        config=JobConfig(parent_directory="/test", quality=90),
        status=JobStatus.PROCESSING,
        created_at=datetime.now(),
        started_at=datetime.now(),
        completed_at=None,
        total_images=10,
        processed_images=0,
        output_directory="/test_out",
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=10,
        image_files=[
            ImageFile(
                absolute_path=f"/test/img{i}.jpg",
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
    
    # Mark some images as completed
    result = CompressionResult(
        success=True,
        input_size=1000,
        output_size=800,
        compression_ratio=0.8,
        error=None,
    )
    
    for i in range(5):
        await state_manager.mark_image_completed("test-job", f"img{i}.jpg", result)
    
    # Wait a bit
    await asyncio.sleep(1.5)
    
    # Get progress
    progress = await progress_tracker.get_progress("test-job")
    
    # Should have an estimated completion time
    if progress.processing_rate > 0:
        assert progress.estimated_completion is not None
        assert progress.estimated_completion > datetime.now()


@pytest.mark.asyncio
async def test_get_completed_directories(progress_tracker, state_manager):
    """Test getting completed directories."""
    # Create a job with subdirectories
    job = Job(
        job_id="test-job",
        config=JobConfig(parent_directory="/test/photos", quality=90),
        status=JobStatus.PROCESSING,
        created_at=datetime.now(),
        started_at=datetime.now(),
        completed_at=None,
        total_images=3,
        processed_images=0,
        output_directory="/test/photos_compressed",
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=3,
        image_files=[
            ImageFile(
                absolute_path="/test/photos/subdir/img1.jpg",
                relative_path="subdir/img1.jpg",
                size_bytes=1000,
                extension="jpg",
            ),
            ImageFile(
                absolute_path="/test/photos/subdir/img2.jpg",
                relative_path="subdir/img2.jpg",
                size_bytes=1000,
                extension="jpg",
            ),
            ImageFile(
                absolute_path="/test/photos/other/img3.jpg",
                relative_path="other/img3.jpg",
                size_bytes=1000,
                extension="jpg",
            ),
        ],
        total_size_bytes=3000,
        errors=[],
    )
    
    await state_manager.create_job_state(job, scan_result)
    
    # Mark directory as completed
    await state_manager.mark_directory_completed("test-job", "/test/photos/subdir")
    
    # Get completed directories
    completed = await progress_tracker.get_completed_directories("test-job")
    
    assert len(completed) >= 1
    assert any(d.original_path == "/test/photos/subdir" for d in completed)


@pytest.mark.asyncio
async def test_reset_job_tracking(progress_tracker, state_manager):
    """Test resetting job tracking data."""
    # Create a job
    job = Job(
        job_id="test-job",
        config=JobConfig(parent_directory="/test", quality=90),
        status=JobStatus.PROCESSING,
        created_at=datetime.now(),
        started_at=datetime.now(),
        completed_at=None,
        total_images=5,
        processed_images=0,
        output_directory="/test_out",
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=5,
        image_files=[
            ImageFile(
                absolute_path=f"/test/img{i}.jpg",
                relative_path=f"img{i}.jpg",
                size_bytes=1000,
                extension="jpg",
            )
            for i in range(5)
        ],
        total_size_bytes=5000,
        errors=[],
    )
    
    await state_manager.create_job_state(job, scan_result)
    
    # Get progress to initialize tracking
    await progress_tracker.get_progress("test-job")
    
    # Reset tracking
    progress_tracker.reset_job_tracking("test-job")
    
    # Get progress again - should reinitialize
    progress = await progress_tracker.get_progress("test-job")
    assert progress is not None
