"""Unit tests for configuration management."""

import pytest
import os

from app.config import Config, load_config, validate_config, get_config


def test_config_defaults():
    """Test default configuration values."""
    config = Config()
    
    assert config.host == "0.0.0.0"
    assert config.port == 8000
    assert config.worker_threads == 2
    assert config.max_concurrent_jobs == 3
    assert config.default_quality == 90


def test_config_validation_valid():
    """Test validation of valid configuration."""
    config = Config()
    
    is_valid, error = config.validate()
    
    assert is_valid is True
    assert error == ""


def test_config_validation_invalid_port():
    """Test validation fails for invalid port."""
    config = Config(port=70000)
    
    is_valid, error = config.validate()
    
    assert is_valid is False
    assert "port" in error.lower()


def test_config_validation_invalid_port_zero():
    """Test validation fails for port 0."""
    config = Config(port=0)
    
    is_valid, error = config.validate()
    
    assert is_valid is False
    assert "port" in error.lower()


def test_config_validation_invalid_worker_threads():
    """Test validation fails for invalid worker threads."""
    config = Config(worker_threads=0)
    
    is_valid, error = config.validate()
    
    assert is_valid is False
    assert "worker" in error.lower()


def test_config_validation_too_many_worker_threads():
    """Test validation fails for too many worker threads."""
    config = Config(worker_threads=100)
    
    is_valid, error = config.validate()
    
    assert is_valid is False
    assert "worker" in error.lower()


def test_config_validation_invalid_max_concurrent_jobs():
    """Test validation fails for invalid max concurrent jobs."""
    config = Config(max_concurrent_jobs=0)
    
    is_valid, error = config.validate()
    
    assert is_valid is False
    assert "concurrent" in error.lower()


def test_config_validation_invalid_quality():
    """Test validation fails for invalid quality."""
    config = Config(default_quality=150)
    
    is_valid, error = config.validate()
    
    assert is_valid is False
    assert "quality" in error.lower()


def test_config_validation_invalid_quality_zero():
    """Test validation fails for quality 0."""
    config = Config(default_quality=0)
    
    is_valid, error = config.validate()
    
    assert is_valid is False
    assert "quality" in error.lower()


def test_config_validation_invalid_log_level():
    """Test validation fails for invalid log level."""
    config = Config(log_level="INVALID")
    
    is_valid, error = config.validate()
    
    assert is_valid is False
    assert "log level" in error.lower()


def test_load_config_from_defaults():
    """Test loading configuration with defaults."""
    # Clear any environment variables
    env_vars = ["HOST", "PORT", "WORKER_THREADS", "MAX_CONCURRENT_JOBS", 
                "DATABASE_PATH", "LOG_LEVEL", "LOG_FILE", "DEFAULT_QUALITY"]
    
    original_values = {}
    for var in env_vars:
        original_values[var] = os.environ.get(var)
        if var in os.environ:
            del os.environ[var]
    
    try:
        config = load_config()
        
        assert config.host == "0.0.0.0"
        assert config.port == 8000
        assert config.worker_threads == 2
    
    finally:
        # Restore original environment
        for var, value in original_values.items():
            if value is not None:
                os.environ[var] = value


def test_load_config_from_environment():
    """Test loading configuration from environment variables."""
    # Set environment variables
    os.environ["HOST"] = "127.0.0.1"
    os.environ["PORT"] = "9000"
    os.environ["WORKER_THREADS"] = "4"
    os.environ["DEFAULT_QUALITY"] = "85"
    
    try:
        config = load_config()
        
        assert config.host == "127.0.0.1"
        assert config.port == 9000
        assert config.worker_threads == 4
        assert config.default_quality == 85
    
    finally:
        # Clean up
        del os.environ["HOST"]
        del os.environ["PORT"]
        del os.environ["WORKER_THREADS"]
        del os.environ["DEFAULT_QUALITY"]


def test_validate_config_raises_on_invalid():
    """Test that validate_config raises exception for invalid config."""
    config = Config(port=70000)
    
    with pytest.raises(ValueError) as exc_info:
        validate_config(config)
    
    assert "invalid configuration" in str(exc_info.value).lower()


def test_validate_config_passes_on_valid():
    """Test that validate_config passes for valid config."""
    config = Config()
    
    # Should not raise
    validate_config(config)


def test_get_config():
    """Test getting validated configuration."""
    # Clear environment
    env_vars = ["HOST", "PORT", "WORKER_THREADS", "MAX_CONCURRENT_JOBS", 
                "DATABASE_PATH", "LOG_LEVEL", "LOG_FILE", "DEFAULT_QUALITY"]
    
    original_values = {}
    for var in env_vars:
        original_values[var] = os.environ.get(var)
        if var in os.environ:
            del os.environ[var]
    
    try:
        config = get_config()
        
        assert config is not None
        assert isinstance(config, Config)
    
    finally:
        # Restore original environment
        for var, value in original_values.items():
            if value is not None:
                os.environ[var] = value


def test_get_config_raises_on_invalid_env():
    """Test that get_config raises exception for invalid environment."""
    os.environ["PORT"] = "invalid"
    
    try:
        with pytest.raises(ValueError):
            get_config()
    
    finally:
        del os.environ["PORT"]


def test_config_edge_case_port_1():
    """Test that port 1 is valid."""
    config = Config(port=1)
    
    is_valid, error = config.validate()
    
    assert is_valid is True


def test_config_edge_case_port_65535():
    """Test that port 65535 is valid."""
    config = Config(port=65535)
    
    is_valid, error = config.validate()
    
    assert is_valid is True


def test_config_edge_case_quality_1():
    """Test that quality 1 is valid."""
    config = Config(default_quality=1)
    
    is_valid, error = config.validate()
    
    assert is_valid is True


def test_config_edge_case_quality_100():
    """Test that quality 100 is valid."""
    config = Config(default_quality=100)
    
    is_valid, error = config.validate()
    
    assert is_valid is True
