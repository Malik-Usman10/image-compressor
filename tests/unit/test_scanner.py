"""Unit tests for DirectoryScanner."""

import pytest
import tempfile
import os
from pathlib import Path

from app.scanner import DirectoryScanner


@pytest.fixture
def scanner():
    """Create a DirectoryScanner instance."""
    return DirectoryScanner()


@pytest.fixture
def temp_image_dir():
    """Create a temporary directory with test images."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create some test image files
        Path(tmpdir, "image1.jpg").touch()
        Path(tmpdir, "image2.JPG").touch()  # Test case insensitivity
        Path(tmpdir, "image3.png").touch()
        Path(tmpdir, "image4.webp").touch()
        Path(tmpdir, "document.txt").touch()  # Non-image file
        Path(tmpdir, ".hidden.jpg").touch()  # Hidden file
        
        # Create subdirectory with images
        subdir = Path(tmpdir, "subdir")
        subdir.mkdir()
        Path(subdir, "image5.jpeg").touch()
        Path(subdir, "image6.PNG").touch()
        
        # Create nested subdirectory
        nested = Path(subdir, "nested")
        nested.mkdir()
        Path(nested, "image7.jpg").touch()
        
        yield tmpdir


def test_is_image_file(scanner):
    """Test image file detection."""
    assert scanner.is_image_file("test.jpg") is True
    assert scanner.is_image_file("test.JPG") is True
    assert scanner.is_image_file("test.jpeg") is True
    assert scanner.is_image_file("test.JPEG") is True
    assert scanner.is_image_file("test.png") is True
    assert scanner.is_image_file("test.PNG") is True
    assert scanner.is_image_file("test.webp") is True
    assert scanner.is_image_file("test.WEBP") is True
    
    # Non-image files
    assert scanner.is_image_file("test.txt") is False
    assert scanner.is_image_file("test.pdf") is False
    assert scanner.is_image_file("test.doc") is False
    assert scanner.is_image_file("test") is False


def test_get_relative_path(scanner):
    """Test relative path calculation."""
    root = "/home/user/photos"
    file_path = "/home/user/photos/vacation/beach.jpg"
    
    relative = scanner.get_relative_path(file_path, root)
    assert relative == "vacation/beach.jpg"


def test_scan_empty_directory(scanner):
    """Test scanning an empty directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = scanner.scan_directory(tmpdir)
        
        assert result.total_images == 0
        assert len(result.image_files) == 0
        assert result.total_size_bytes == 0
        assert len(result.errors) == 0


def test_scan_directory_with_images(scanner, temp_image_dir):
    """Test scanning a directory with images."""
    result = scanner.scan_directory(temp_image_dir)
    
    # Should find 7 images (excluding .hidden.jpg and document.txt)
    assert result.total_images == 7
    assert len(result.image_files) == 7
    
    # Check that all found files are images
    for img in result.image_files:
        assert img.extension in ['jpg', 'jpeg', 'png', 'webp']
        assert img.size_bytes >= 0
        assert img.absolute_path
        assert img.relative_path


def test_scan_directory_preserves_hierarchy(scanner, temp_image_dir):
    """Test that scanning preserves directory hierarchy."""
    result = scanner.scan_directory(temp_image_dir)
    
    # Check that relative paths preserve structure
    relative_paths = [img.relative_path for img in result.image_files]
    
    # Should have files in root
    assert any(not '/' in path for path in relative_paths)
    
    # Should have files in subdir
    assert any(path.startswith('subdir/') for path in relative_paths)
    
    # Should have files in nested subdir
    assert any(path.startswith('subdir/nested/') for path in relative_paths)


def test_scan_nonexistent_directory(scanner):
    """Test scanning a non-existent directory."""
    result = scanner.scan_directory("/nonexistent/path")
    
    assert result.total_images == 0
    assert len(result.image_files) == 0
    assert len(result.errors) > 0
    assert "does not exist" in result.errors[0]


def test_scan_file_instead_of_directory(scanner):
    """Test scanning a file instead of a directory."""
    with tempfile.NamedTemporaryFile() as tmpfile:
        result = scanner.scan_directory(tmpfile.name)
        
        assert result.total_images == 0
        assert len(result.image_files) == 0
        assert len(result.errors) > 0
        assert "not a directory" in result.errors[0]


def test_scan_directory_case_insensitive(scanner, temp_image_dir):
    """Test that extension matching is case-insensitive."""
    result = scanner.scan_directory(temp_image_dir)
    
    # Should find both .jpg and .JPG files
    extensions = [img.extension for img in result.image_files]
    
    # All extensions should be lowercase in the result
    assert all(ext.islower() for ext in extensions)


def test_scan_directory_excludes_hidden_files(scanner, temp_image_dir):
    """Test that hidden files are excluded."""
    result = scanner.scan_directory(temp_image_dir)
    
    # Should not include .hidden.jpg
    filenames = [Path(img.absolute_path).name for img in result.image_files]
    assert '.hidden.jpg' not in filenames


def test_scan_directory_excludes_non_images(scanner, temp_image_dir):
    """Test that non-image files are excluded."""
    result = scanner.scan_directory(temp_image_dir)
    
    # Should not include document.txt
    filenames = [Path(img.absolute_path).name for img in result.image_files]
    assert 'document.txt' not in filenames


def test_scan_directory_calculates_total_size(scanner, temp_image_dir):
    """Test that total size is calculated correctly."""
    # Write some data to files
    test_file = Path(temp_image_dir, "test.jpg")
    test_file.write_bytes(b"x" * 1000)
    
    result = scanner.scan_directory(temp_image_dir)
    
    # Total size should be at least 1000 bytes
    assert result.total_size_bytes >= 1000
    
    # Total size should equal sum of individual file sizes
    calculated_total = sum(img.size_bytes for img in result.image_files)
    assert result.total_size_bytes == calculated_total
