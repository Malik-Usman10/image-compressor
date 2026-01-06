"""Data models for the image compressor."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


class JobStatus(Enum):
    """Job lifecycle states."""
    CREATED = "created"
    SCANNING = "scanning"
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ImageFile:
    """Represents a discovered image file."""
    absolute_path: str
    relative_path: str
    size_bytes: int
    extension: str


@dataclass
class ScanResult:
    """Result of directory scanning operation."""
    total_images: int
    image_files: list[ImageFile]
    total_size_bytes: int
    errors: list[str]


@dataclass
class JobConfig:
    """Configuration for compression job."""
    parent_directory: str
    quality: int  # 1-100
    output_suffix: str = "_compressed"
    output_directory: Optional[str] = None
    
    def validate(self) -> tuple[bool, str]:
        """Validate configuration parameters."""
        if not 1 <= self.quality <= 100:
            return False, "Quality must be between 1 and 100"
        if not self.parent_directory:
            return False, "Parent directory is required"
        return True, ""


@dataclass
class Job:
    """Represents a compression job."""
    job_id: str
    config: JobConfig
    status: JobStatus
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    total_images: int
    processed_images: int
    output_directory: str
    errors: list[str]


@dataclass
class CompressionResult:
    """Result of single image compression."""
    success: bool
    input_size: int
    output_size: int
    compression_ratio: float
    error: Optional[str]


@dataclass
class JobProgress:
    """Real-time progress information."""
    job_id: str
    total_images: int
    processed_images: int
    percentage: float
    completed_directories: list[str]
    current_file: Optional[str]
    processing_rate: float
    estimated_completion: Optional[datetime]


@dataclass
class CompletedDirectory:
    """Information about fully processed directory."""
    original_path: str
    output_path: str
    image_count: int
    space_saved_bytes: int
    completed_at: datetime
