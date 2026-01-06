"""Unit tests for OutputDirectoryManager."""

import pytest
import tempfile
import os
from pathlib import Path

from app.output_manager import OutputDirectoryManager


@pytest.fixture
def manager():
    """Create an OutputDirectoryManager instance."""
    return OutputDirectoryManager()


@pytest.fixture
def temp_dir():
    """Create a temporary directory for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


def test_generate_output_path_basic(manager, temp_dir):
    """Test basic output path generation."""
    parent_dir = os.path.join(temp_dir, "photos")
    os.makedirs(parent_dir)
    
    output_path = manager.generate_output_path(parent_dir, "_compressed")
    
    assert output_path.endswith("photos_compressed")
    assert Path(output_path).parent == Path(temp_dir)


def test_generate_output_path_with_conflict(manager, temp_dir):
    """Test output path generation with naming conflict."""
    parent_dir = os.path.join(temp_dir, "photos")
    os.makedirs(parent_dir)
    
    # Create conflicting directory
    conflict_dir = os.path.join(temp_dir, "photos_compressed")
    os.makedirs(conflict_dir)
    
    output_path = manager.generate_output_path(parent_dir, "_compressed")
    
    # Should generate photos_compressed_1
    assert output_path.endswith("photos_compressed_1")


def test_generate_output_path_with_multiple_conflicts(manager, temp_dir):
    """Test output path generation with multiple naming conflicts."""
    parent_dir = os.path.join(temp_dir, "photos")
    os.makedirs(parent_dir)
    
    # Create multiple conflicting directories
    os.makedirs(os.path.join(temp_dir, "photos_compressed"))
    os.makedirs(os.path.join(temp_dir, "photos_compressed_1"))
    os.makedirs(os.path.join(temp_dir, "photos_compressed_2"))
    
    output_path = manager.generate_output_path(parent_dir, "_compressed")
    
    # Should generate photos_compressed_3
    assert output_path.endswith("photos_compressed_3")


def test_generate_output_path_custom_suffix(manager, temp_dir):
    """Test output path generation with custom suffix."""
    parent_dir = os.path.join(temp_dir, "images")
    os.makedirs(parent_dir)
    
    output_path = manager.generate_output_path(parent_dir, "_processed")
    
    assert output_path.endswith("images_processed")


def test_create_mirror_structure_simple(manager, temp_dir):
    """Test creating mirrored directory structure."""
    output_root = os.path.join(temp_dir, "output")
    relative_path = "subdir/image.jpg"
    
    result_dir = manager.create_mirror_structure(relative_path, output_root)
    
    # Should create output/subdir
    expected_dir = os.path.join(output_root, "subdir")
    assert os.path.exists(expected_dir)
    assert os.path.isdir(expected_dir)


def test_create_mirror_structure_nested(manager, temp_dir):
    """Test creating nested mirrored directory structure."""
    output_root = os.path.join(temp_dir, "output")
    relative_path = "a/b/c/d/image.jpg"
    
    result_dir = manager.create_mirror_structure(relative_path, output_root)
    
    # Should create output/a/b/c/d
    expected_dir = os.path.join(output_root, "a", "b", "c", "d")
    assert os.path.exists(expected_dir)
    assert os.path.isdir(expected_dir)


def test_create_mirror_structure_root_file(manager, temp_dir):
    """Test creating structure for file in root."""
    output_root = os.path.join(temp_dir, "output")
    relative_path = "image.jpg"
    
    result_dir = manager.create_mirror_structure(relative_path, output_root)
    
    # Should create output directory
    assert os.path.exists(output_root)
    assert os.path.isdir(output_root)


def test_create_mirror_structure_idempotent(manager, temp_dir):
    """Test that creating structure multiple times is safe."""
    output_root = os.path.join(temp_dir, "output")
    relative_path = "subdir/image.jpg"
    
    # Create once
    manager.create_mirror_structure(relative_path, output_root)
    
    # Create again - should not raise error
    manager.create_mirror_structure(relative_path, output_root)
    
    expected_dir = os.path.join(output_root, "subdir")
    assert os.path.exists(expected_dir)


def test_validate_output_path_valid(manager, temp_dir):
    """Test validating non-overlapping paths."""
    input_path = os.path.join(temp_dir, "input")
    output_path = os.path.join(temp_dir, "output")
    
    is_valid, error = manager.validate_output_path(input_path, output_path)
    
    assert is_valid is True
    assert error == ""


def test_validate_output_path_output_inside_input(manager, temp_dir):
    """Test validation fails when output is inside input."""
    input_path = os.path.join(temp_dir, "input")
    output_path = os.path.join(temp_dir, "input", "output")
    
    is_valid, error = manager.validate_output_path(input_path, output_path)
    
    assert is_valid is False
    assert "inside input" in error.lower()


def test_validate_output_path_input_inside_output(manager, temp_dir):
    """Test validation fails when input is inside output."""
    input_path = os.path.join(temp_dir, "output", "input")
    output_path = os.path.join(temp_dir, "output")
    
    is_valid, error = manager.validate_output_path(input_path, output_path)
    
    assert is_valid is False
    assert "inside output" in error.lower()


def test_validate_output_path_same_directory(manager, temp_dir):
    """Test validation fails when input and output are the same."""
    same_path = os.path.join(temp_dir, "same")
    
    is_valid, error = manager.validate_output_path(same_path, same_path)
    
    assert is_valid is False
    assert "cannot be the same" in error.lower()


def test_validate_output_path_siblings(manager, temp_dir):
    """Test validation succeeds for sibling directories."""
    input_path = os.path.join(temp_dir, "input")
    output_path = os.path.join(temp_dir, "output")
    
    is_valid, error = manager.validate_output_path(input_path, output_path)
    
    assert is_valid is True


def test_get_output_file_path(manager, temp_dir):
    """Test getting output file path."""
    output_root = os.path.join(temp_dir, "output")
    relative_path = "subdir/image.jpg"
    
    output_file = manager.get_output_file_path(relative_path, output_root)
    
    expected = os.path.join(output_root, "subdir", "image.jpg")
    assert output_file == expected


def test_ensure_parent_directories_exist(manager, temp_dir):
    """Test ensuring parent directories exist."""
    file_path = os.path.join(temp_dir, "a", "b", "c", "file.jpg")
    
    manager.ensure_parent_directories_exist(file_path)
    
    parent_dir = os.path.dirname(file_path)
    assert os.path.exists(parent_dir)
    assert os.path.isdir(parent_dir)


def test_ensure_parent_directories_exist_idempotent(manager, temp_dir):
    """Test that ensuring directories multiple times is safe."""
    file_path = os.path.join(temp_dir, "a", "b", "file.jpg")
    
    # Call twice
    manager.ensure_parent_directories_exist(file_path)
    manager.ensure_parent_directories_exist(file_path)
    
    parent_dir = os.path.dirname(file_path)
    assert os.path.exists(parent_dir)


def test_output_path_is_sibling_of_input(manager, temp_dir):
    """Test that generated output path is a sibling of input."""
    parent_dir = os.path.join(temp_dir, "photos")
    os.makedirs(parent_dir)
    
    output_path = manager.generate_output_path(parent_dir, "_compressed")
    
    # Both should have the same parent
    assert Path(parent_dir).parent == Path(output_path).parent


def test_generate_output_path_permission_fallback(temp_dir):
    """Test that generating output path falls back to data dir if parent is not writable."""
    base_data_dir = os.path.join(temp_dir, "data")
    os.makedirs(base_data_dir)
    
    manager = OutputDirectoryManager(base_data_dir=base_data_dir)
    
    # Create input directory
    input_dir = os.path.join(temp_dir, "restricted", "photos")
    os.makedirs(input_dir)
    
    # Mock os.access to return False for write access to the parent of input_dir
    parent_of_input = Path(input_dir).parent
    
    import unittest.mock as mock
    with mock.patch("os.access") as mock_access:
        def side_effect(path, mode):
            if str(path) == str(parent_of_input) and mode == os.W_OK:
                return False
            return True
        mock_access.side_effect = side_effect
        
        output_path = manager.generate_output_path(input_dir, "_compressed")
        
        # Should be inside base_data_dir/output
        expected_root = Path(base_data_dir) / "output"
        assert Path(output_path).parent == expected_root
        assert Path(output_path).name == "photos_compressed"
        assert os.path.exists(expected_root)


def test_generate_output_path_preserves_parent_location(manager, temp_dir):
    """Test that output is created at same level as input."""
    # Create nested input directory
    parent_dir = os.path.join(temp_dir, "level1", "level2", "photos")
    os.makedirs(parent_dir)
    
    output_path = manager.generate_output_path(parent_dir, "_compressed")
    
    # Output should be in level2, not in temp_dir
    expected_parent = os.path.join(temp_dir, "level1", "level2")
    assert Path(output_path).parent == Path(expected_parent)
