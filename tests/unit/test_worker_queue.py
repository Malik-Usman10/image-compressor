"""Unit tests for WorkerQueue."""

import pytest
import asyncio
import tempfile
import os
from datetime import datetime
from pathlib import Path
from PIL import Image

from app.database import init_database
from app.state_manager import StateManager
from app.worker_queue import WorkerQueue, Worker
from app.compression_engine import CompressionEngine
from app.output_manager import OutputDirectoryManager
from app.models import (
    Job,
    JobConfig,
    JobStatus,
    ImageFile,
    ScanResult,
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
def temp_dir():
    """Create a temporary directory for test files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


def create_test_image(path: str, size: tuple = (50, 50)):
    """Helper to create a test image."""
    img = Image.new('RGB', size, color='blue')
    img.save(path, 'JPEG')


@pytest.mark.asyncio
async def test_worker_process_image(state_manager, temp_dir):
    """Test worker processing a single image."""
    # Create test image
    input_dir = os.path.join(temp_dir, "input")
    output_dir = os.path.join(temp_dir, "output")
    os.makedirs(input_dir)
    
    input_path = os.path.join(input_dir, "test.jpg")
    create_test_image(input_path)
    
    # Create job
    job = Job(
        job_id="test-job",
        config=JobConfig(parent_directory=input_dir, quality=90),
        status=JobStatus.PROCESSING,
        created_at=datetime.now(),
        started_at=datetime.now(),
        completed_at=None,
        total_images=1,
        processed_images=0,
        output_directory=output_dir,
        errors=[],
    )
    
    image_file = ImageFile(
        absolute_path=input_path,
        relative_path="test.jpg",
        size_bytes=os.path.getsize(input_path),
        extension="jpg",
    )
    
    # Create job state
    scan_result = ScanResult(
        total_images=1,
        image_files=[image_file],
        total_size_bytes=image_file.size_bytes,
        errors=[],
    )
    await state_manager.create_job_state(job, scan_result)
    
    # Process image
    worker = Worker(
        state_manager=state_manager,
        compression_engine=CompressionEngine(),
        output_manager=OutputDirectoryManager(),
    )
    
    success = await worker.process_image(job, image_file)
    
    assert success is True
    
    # Verify output exists
    output_path = os.path.join(output_dir, "test.jpg")
    assert os.path.exists(output_path)
    
    # Verify state was updated
    progress = await state_manager.get_job_progress("test-job")
    assert progress.processed_images == 1


@pytest.mark.asyncio
async def test_worker_queue_enqueue_job(state_manager, temp_dir):
    """Test enqueueing a job."""
    # Create test images
    input_dir = os.path.join(temp_dir, "input")
    output_dir = os.path.join(temp_dir, "output")
    os.makedirs(input_dir)
    
    image_files = []
    for i in range(3):
        input_path = os.path.join(input_dir, f"test{i}.jpg")
        create_test_image(input_path)
        image_files.append(
            ImageFile(
                absolute_path=input_path,
                relative_path=f"test{i}.jpg",
                size_bytes=os.path.getsize(input_path),
                extension="jpg",
            )
        )
    
    # Create job
    job = Job(
        job_id="test-job",
        config=JobConfig(parent_directory=input_dir, quality=90),
        status=JobStatus.QUEUED,
        created_at=datetime.now(),
        started_at=None,
        completed_at=None,
        total_images=3,
        processed_images=0,
        output_directory=output_dir,
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=3,
        image_files=image_files,
        total_size_bytes=sum(img.size_bytes for img in image_files),
        errors=[],
    )
    await state_manager.create_job_state(job, scan_result)
    
    # Create worker queue
    queue = WorkerQueue(
        max_workers=2,
        state_manager=state_manager,
    )
    
    # Enqueue job
    await queue.enqueue_job(job)
    
    # Job should be active
    assert queue.is_job_active("test-job")
    
    # Wait for job to complete
    await asyncio.sleep(2)
    
    # Job should no longer be active
    assert not queue.is_job_active("test-job")
    
    # Verify all images were processed
    progress = await state_manager.get_job_progress("test-job")
    assert progress.processed_images == 3
    
    # Verify outputs exist
    for i in range(3):
        output_path = os.path.join(output_dir, f"test{i}.jpg")
        assert os.path.exists(output_path)
    
    await queue.shutdown(wait=False)


@pytest.mark.asyncio
async def test_worker_queue_concurrency_limit(state_manager, temp_dir):
    """Test that worker queue respects concurrency limits."""
    queue = WorkerQueue(
        max_workers=2,
        state_manager=state_manager,
    )
    
    # Max workers should be 2
    assert queue.max_workers == 2
    
    await queue.shutdown(wait=False)


@pytest.mark.asyncio
async def test_worker_queue_cancel_job(state_manager, temp_dir):
    """Test cancelling a job."""
    # Create test images
    input_dir = os.path.join(temp_dir, "input")
    output_dir = os.path.join(temp_dir, "output")
    os.makedirs(input_dir)
    
    # Create many images to ensure job takes time
    image_files = []
    for i in range(100):
        input_path = os.path.join(input_dir, f"test{i}.jpg")
        create_test_image(input_path, size=(200, 200))
        image_files.append(
            ImageFile(
                absolute_path=input_path,
                relative_path=f"test{i}.jpg",
                size_bytes=os.path.getsize(input_path),
                extension="jpg",
            )
        )
    
    # Create job
    job = Job(
        job_id="test-job",
        config=JobConfig(parent_directory=input_dir, quality=90),
        status=JobStatus.QUEUED,
        created_at=datetime.now(),
        started_at=None,
        completed_at=None,
        total_images=100,
        processed_images=0,
        output_directory=output_dir,
        errors=[],
    )
    
    scan_result = ScanResult(
        total_images=100,
        image_files=image_files,
        total_size_bytes=sum(img.size_bytes for img in image_files),
        errors=[],
    )
    await state_manager.create_job_state(job, scan_result)
    
    # Create worker queue
    queue = WorkerQueue(
        max_workers=1,
        state_manager=state_manager,
    )
    
    # Enqueue job
    await queue.enqueue_job(job)
    
    # Wait a bit for processing to start
    await asyncio.sleep(0.1)
    
    # Cancel job
    cancelled = await queue.cancel_job("test-job")
    assert cancelled is True
    
    # Verify job status
    job_state = await state_manager.get_job("test-job")
    assert job_state.status == JobStatus.CANCELLED
    
    await queue.shutdown(wait=False)


@pytest.mark.asyncio
async def test_worker_queue_shutdown(state_manager):
    """Test worker queue shutdown."""
    queue = WorkerQueue(
        max_workers=2,
        state_manager=state_manager,
    )
    
    await queue.shutdown(wait=False)
    
    # Should not be able to enqueue after shutdown
    job = Job(
        job_id="test-job",
        config=JobConfig(parent_directory="/test", quality=90),
        status=JobStatus.QUEUED,
        created_at=datetime.now(),
        started_at=None,
        completed_at=None,
        total_images=0,
        processed_images=0,
        output_directory="/test_out",
        errors=[],
    )
    
    with pytest.raises(RuntimeError):
        await queue.enqueue_job(job)


@pytest.mark.asyncio
async def test_worker_queue_get_active_job_count(state_manager, temp_dir):
    """Test getting active job count."""
    queue = WorkerQueue(
        max_workers=2,
        state_manager=state_manager,
    )
    
    # Initially no active jobs
    assert queue.get_active_job_count() == 0
    
    # Create a simple job
    input_dir = os.path.join(temp_dir, "input")
    output_dir = os.path.join(temp_dir, "output")
    os.makedirs(input_dir)
    
    input_path = os.path.join(input_dir, "test.jpg")
    create_test_image(input_path)
    
    job = Job(
        job_id="test-job",
        config=JobConfig(parent_directory=input_dir, quality=90),
        status=JobStatus.QUEUED,
        created_at=datetime.now(),
        started_at=None,
        completed_at=None,
        total_images=1,
        processed_images=0,
        output_directory=output_dir,
        errors=[],
    )
    
    image_file = ImageFile(
        absolute_path=input_path,
        relative_path="test.jpg",
        size_bytes=os.path.getsize(input_path),
        extension="jpg",
    )
    
    scan_result = ScanResult(
        total_images=1,
        image_files=[image_file],
        total_size_bytes=image_file.size_bytes,
        errors=[],
    )
    await state_manager.create_job_state(job, scan_result)
    
    # Enqueue job
    await queue.enqueue_job(job)
    
    # Should have 1 active job
    assert queue.get_active_job_count() == 1
    
    # Wait for completion
    await asyncio.sleep(1)
    
    # Should be back to 0
    assert queue.get_active_job_count() == 0
    
    await queue.shutdown(wait=False)

@pytest.mark.asyncio
async def test_worker_queue_sequential_processing(state_manager, temp_dir):
    """Test that jobs are processed sequentially, one at a time."""
    from datetime import datetime
    from app.models import Job, JobStatus, ScanResult
    
    queue = WorkerQueue(max_workers=2, state_manager=state_manager)
    
    # Create two jobs
    jobs = []
    for i in range(2):
        input_dir = os.path.join(temp_dir, f"input_seq_{i}")
        os.makedirs(input_dir)
        # Create a few images so it takes a moment
        for j in range(20):
            img = Image.new('RGB', (10, 10), color='blue')
            img.save(os.path.join(input_dir, f"img_{j}.jpg"), "JPEG")
            
        config = JobConfig(parent_directory=input_dir, quality=90)
        job = Job(
            job_id=f"job_seq_{i}",
            config=config,
            status=JobStatus.QUEUED,
            created_at=datetime.now(),
            started_at=None,
            completed_at=None,
            total_images=20,
            processed_images=0,
            output_directory=os.path.join(temp_dir, f"output_seq_{i}"),
            errors=[],
        )
        jobs.append(job)
        # Manually create state since we're bypassing JobManager
        await state_manager.create_job_state(job, ScanResult(20, [], 2000, []))

    # Enqueue both
    await queue.enqueue_job(jobs[0])
    await queue.enqueue_job(jobs[1])

    # Wait a bit for the first one to start
    await asyncio.sleep(0.5)
    
    # Check statuses
    job0 = await state_manager.get_job("job_seq_0")
    job1 = await state_manager.get_job("job_seq_1")
    
    # One should be processing, the other should still be queued
    assert job0.status == JobStatus.PROCESSING
    assert job1.status == JobStatus.QUEUED
    
    await queue.shutdown(wait=False)
