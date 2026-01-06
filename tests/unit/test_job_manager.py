"""Unit tests for JobManager."""

import pytest
import tempfile
import os
from pathlib import Path
from PIL import Image

from app.database import init_database
from app.state_manager import StateManager
from app.worker_queue import WorkerQueue
from app.job_manager import JobManager
from app.models import JobConfig, JobStatus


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
async def worker_queue(state_manager):
    """Create a WorkerQueue instance."""
    queue = WorkerQueue(max_workers=2, state_manager=state_manager)
    yield queue
    await queue.shutdown(wait=False)


@pytest.fixture
async def job_manager(state_manager, worker_queue):
    """Create a JobManager instance."""
    return JobManager(
        state_manager=state_manager,
        worker_queue=worker_queue,
    )


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


def create_test_image(path: str):
    """Helper to create a test image."""
    img = Image.new('RGB', (50, 50), color='green')
    img.save(path, 'JPEG')


@pytest.mark.asyncio
async def test_create_job(job_manager, temp_dir):
    """Test creating a job."""
    # Create test images
    input_dir = os.path.join(temp_dir, "photos")
    os.makedirs(input_dir)
    
    for i in range(3):
        create_test_image(os.path.join(input_dir, f"img{i}.jpg"))
    
    # Create job
    config = JobConfig(
        parent_directory=input_dir,
        quality=85,
        output_suffix="_compressed",
    )
    
    job = await job_manager.create_job(config)
    
    assert job is not None
    assert job.job_id is not None
    assert job.total_images == 3
    assert job.status in [JobStatus.QUEUED, JobStatus.PROCESSING]
    assert job.output_directory.endswith("photos_compressed")


@pytest.mark.asyncio
async def test_create_job_invalid_config(job_manager, temp_dir):
    """Test creating a job with invalid configuration."""
    config = JobConfig(
        parent_directory="/nonexistent",
        quality=150,  # Invalid quality
    )
    
    with pytest.raises(ValueError):
        await job_manager.create_job(config)


@pytest.mark.asyncio
async def test_create_job_no_images(job_manager, temp_dir):
    """Test creating a job with no images."""
    # Create empty directory
    input_dir = os.path.join(temp_dir, "empty")
    os.makedirs(input_dir)
    
    config = JobConfig(
        parent_directory=input_dir,
        quality=90,
    )
    
    job = await job_manager.create_job(config)
    
    assert job.total_images == 0
    assert job.status == JobStatus.COMPLETED


@pytest.mark.asyncio
async def test_get_job(job_manager, temp_dir):
    """Test retrieving a job by ID."""
    # Create test images
    input_dir = os.path.join(temp_dir, "photos")
    os.makedirs(input_dir)
    create_test_image(os.path.join(input_dir, "img.jpg"))
    
    # Create job
    config = JobConfig(parent_directory=input_dir, quality=90)
    created_job = await job_manager.create_job(config)
    
    # Retrieve job
    retrieved_job = await job_manager.get_job(created_job.job_id)
    
    assert retrieved_job is not None
    assert retrieved_job.job_id == created_job.job_id


@pytest.mark.asyncio
async def test_get_nonexistent_job(job_manager):
    """Test retrieving a non-existent job."""
    job = await job_manager.get_job("nonexistent-id")
    assert job is None


@pytest.mark.asyncio
async def test_list_jobs(job_manager, temp_dir):
    """Test listing all jobs."""
    # Create multiple jobs
    for i in range(3):
        input_dir = os.path.join(temp_dir, f"photos{i}")
        os.makedirs(input_dir)
        create_test_image(os.path.join(input_dir, "img.jpg"))
        
        config = JobConfig(parent_directory=input_dir, quality=90)
        await job_manager.create_job(config)
    
    # List all jobs
    jobs = await job_manager.list_jobs()
    
    assert len(jobs) >= 3


@pytest.mark.asyncio
async def test_list_jobs_by_status(job_manager, temp_dir):
    """Test listing jobs filtered by status."""
    # Create a job
    input_dir = os.path.join(temp_dir, "photos")
    os.makedirs(input_dir)
    create_test_image(os.path.join(input_dir, "img.jpg"))
    
    config = JobConfig(parent_directory=input_dir, quality=90)
    job = await job_manager.create_job(config)
    
    # List jobs by status
    queued_jobs = await job_manager.list_jobs(JobStatus.QUEUED)
    processing_jobs = await job_manager.list_jobs(JobStatus.PROCESSING)
    
    # Job should be in one of these lists
    all_active = queued_jobs + processing_jobs
    assert any(j.job_id == job.job_id for j in all_active)


@pytest.mark.asyncio
async def test_cancel_job(job_manager, temp_dir):
    """Test cancelling a job."""
    # Create test images
    input_dir = os.path.join(temp_dir, "photos")
    os.makedirs(input_dir)
    
    # Create multiple images to ensure job takes time
    for i in range(10):
        create_test_image(os.path.join(input_dir, f"img{i}.jpg"))
    
    config = JobConfig(parent_directory=input_dir, quality=90)
    job = await job_manager.create_job(config)
    
    # Cancel job
    cancelled = await job_manager.cancel_job(job.job_id)
    
    assert cancelled is True
    
    # Verify job status
    updated_job = await job_manager.get_job(job.job_id)
    assert updated_job.status == JobStatus.CANCELLED


@pytest.mark.asyncio
async def test_cancel_nonexistent_job(job_manager):
    """Test cancelling a non-existent job."""
    cancelled = await job_manager.cancel_job("nonexistent-id")
    assert cancelled is False


@pytest.mark.asyncio
async def test_cancel_completed_job(job_manager, temp_dir):
    """Test cancelling a completed job."""
    # Create job with no images (completes immediately)
    input_dir = os.path.join(temp_dir, "empty")
    os.makedirs(input_dir)
    
    config = JobConfig(parent_directory=input_dir, quality=90)
    job = await job_manager.create_job(config)
    
    # Job should be completed
    assert job.status == JobStatus.COMPLETED
    
    # Try to cancel
    cancelled = await job_manager.cancel_job(job.job_id)
    
    # Should not be able to cancel completed job
    assert cancelled is False


@pytest.mark.asyncio
async def test_get_job_statistics(job_manager, temp_dir):
    """Test getting job statistics."""
    # Create some jobs
    for i in range(2):
        input_dir = os.path.join(temp_dir, f"photos{i}")
        os.makedirs(input_dir)
        create_test_image(os.path.join(input_dir, "img.jpg"))
        
        config = JobConfig(parent_directory=input_dir, quality=90)
        await job_manager.create_job(config)
    
    # Get statistics
    stats = await job_manager.get_job_statistics()
    
    assert "total" in stats
    assert "by_status" in stats
    assert stats["total"] >= 2


@pytest.mark.asyncio
async def test_output_path_conflict_resolution(job_manager, temp_dir):
    """Test that output paths are unique when conflicts exist."""
    # Create test directory
    input_dir = os.path.join(temp_dir, "photos")
    os.makedirs(input_dir)
    create_test_image(os.path.join(input_dir, "img.jpg"))
    
    # Create first job
    config1 = JobConfig(parent_directory=input_dir, quality=90)
    job1 = await job_manager.create_job(config1)
    
    # Create the output directory to simulate conflict
    os.makedirs(job1.output_directory, exist_ok=True)
    
    # Create second job with same input
    config2 = JobConfig(parent_directory=input_dir, quality=90)
    job2 = await job_manager.create_job(config2)
    
    # Output directories should be different
    assert job1.output_directory != job2.output_directory
    assert job2.output_directory.endswith("_1")


@pytest.mark.asyncio
async def test_create_job_custom_output_directory(job_manager, temp_dir):
    """Test creating a job with a custom output directory."""
    input_dir = os.path.join(temp_dir, "photos")
    os.makedirs(input_dir)
    create_test_image(os.path.join(input_dir, "img.jpg"))
    
    custom_output = os.path.join(temp_dir, "my_custom_output")
    
    config = JobConfig(
        parent_directory=input_dir,
        quality=90,
        output_directory=custom_output
    )
    
    job = await job_manager.create_job(config)
    
    assert job.output_directory == custom_output
    # The directory itself isn't created until processing starts, 
    # but the job object should reflect the custom path.


@pytest.mark.asyncio
async def test_resume_jobs(job_manager, state_manager, temp_dir):
    """Test resuming incomplete jobs."""
    # Create a job
    input_dir = os.path.join(temp_dir, "photos")
    os.makedirs(input_dir)
    create_test_image(os.path.join(input_dir, "img.jpg"))
    
    config = JobConfig(parent_directory=input_dir, quality=90)
    job = await job_manager.create_job(config)
    
    # Simulate interruption by updating status
    await state_manager.update_job_status(job.job_id, JobStatus.PROCESSING)
    
    # Resume jobs
    resumed = await job_manager.resume_jobs()
    
    # Should have resumed at least one job
    assert len(resumed) >= 1
