"""Configuration management for the application."""

import os
from typing import Optional
from dataclasses import dataclass


@dataclass
class Config:
    """Application configuration."""
    
    # Server configuration
    host: str = "0.0.0.0"
    port: int = 8000
    
    # Worker configuration
    worker_threads: int = 2
    max_concurrent_jobs: int = 3
    
    # Database configuration
    database_path: str = "data/compressor.db"
    
    # Logging configuration
    log_level: str = "INFO"
    log_file: str = "logs/app.log"
    
    # Default compression quality
    default_quality: int = 90
    
    def validate(self) -> tuple[bool, str]:
        """
        Validate configuration values.
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        # Validate port
        if not 1 <= self.port <= 65535:
            return False, f"Port must be between 1 and 65535, got {self.port}"
        
        # Validate worker threads
        if self.worker_threads < 1:
            return False, f"Worker threads must be at least 1, got {self.worker_threads}"
        
        if self.worker_threads > 32:
            return False, f"Worker threads cannot exceed 32, got {self.worker_threads}"
        
        # Validate max concurrent jobs
        if self.max_concurrent_jobs < 1:
            return False, f"Max concurrent jobs must be at least 1, got {self.max_concurrent_jobs}"
        
        # Validate default quality
        if not 1 <= self.default_quality <= 100:
            return False, f"Default quality must be between 1 and 100, got {self.default_quality}"
        
        # Validate log level
        valid_log_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if self.log_level.upper() not in valid_log_levels:
            return False, f"Log level must be one of {valid_log_levels}, got {self.log_level}"
        
        return True, ""


def load_config() -> Config:
    """
    Load configuration from environment variables.
    
    Returns:
        Config object with values from environment or defaults
    """
    config = Config(
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        worker_threads=int(os.getenv("WORKER_THREADS", "2")),
        max_concurrent_jobs=int(os.getenv("MAX_CONCURRENT_JOBS", "3")),
        database_path=os.getenv("DATABASE_PATH", "data/compressor.db"),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        log_file=os.getenv("LOG_FILE", "logs/app.log"),
        default_quality=int(os.getenv("DEFAULT_QUALITY", "90")),
    )
    
    return config


def validate_config(config: Config) -> None:
    """
    Validate configuration and raise exception if invalid.
    
    Args:
        config: Configuration to validate
        
    Raises:
        ValueError: If configuration is invalid
    """
    is_valid, error = config.validate()
    if not is_valid:
        raise ValueError(f"Invalid configuration: {error}")


def get_config() -> Config:
    """
    Get validated configuration.
    
    Returns:
        Validated Config object
        
    Raises:
        ValueError: If configuration is invalid
    """
    config = load_config()
    validate_config(config)
    return config
