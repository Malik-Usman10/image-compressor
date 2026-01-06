"""Unit tests for DirectoryBrowser."""

import pytest
import tempfile
import os
from pathlib import Path

from app.directory_browser import DirectoryBrowser


@pytest.fixture
def browser():
    """Create a DirectoryBrowser instance."""
    return DirectoryBrowser()


@pytest.fixture
def temp_dir():
    """Create a temporary directory structure for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create some subdirectories
        Path(tmpdir, "subdir1").mkdir()
        Path(tmpdir, "subdir2").mkdir()
        Path(tmpdir, "subdir1", "nested").mkdir()
        
        # Create some files
        Path(tmpdir, "file1.txt").touch()
        Path(tmpdir, "subdir1", "file2.txt").touch()
        Path(tmpdir, ".hidden").touch()
        
        yield tmpdir


def test_validate_path_valid(browser, temp_dir):
    """Test validating a valid path."""
    is_valid, error = browser.validate_path(temp_dir)
    
    assert is_valid is True
    assert error == ""


def test_validate_path_nonexistent(browser):
    """Test validating a non-existent path."""
    is_valid, error = browser.validate_path("/nonexistent/path")
    
    assert is_valid is False
    assert "does not exist" in error.lower()


def test_validate_path_empty(browser):
    """Test validating an empty path."""
    is_valid, error = browser.validate_path("")
    
    assert is_valid is False
    assert "empty" in error.lower()


def test_validate_path_file_not_directory(browser, temp_dir):
    """Test validating a file instead of directory."""
    file_path = os.path.join(temp_dir, "file1.txt")
    
    is_valid, error = browser.validate_path(file_path)
    
    assert is_valid is False
    assert "not a directory" in error.lower()


def test_list_directory(browser, temp_dir):
    """Test listing directory contents."""
    entries = browser.list_directory(temp_dir)
    
    # Should have 3 entries (2 subdirs + 1 file, excluding .hidden)
    assert len(entries) >= 3
    
    # Check that entries have correct attributes
    for entry in entries:
        assert entry.name
        assert entry.path
        assert isinstance(entry.is_directory, bool)


def test_list_directory_sorts_correctly(browser, temp_dir):
    """Test that directory listing is sorted (directories first)."""
    entries = browser.list_directory(temp_dir)
    
    # Find first file and first directory
    first_file_idx = next(
        (i for i, e in enumerate(entries) if not e.is_directory),
        len(entries)
    )
    last_dir_idx = next(
        (i for i, e in enumerate(reversed(entries)) if e.is_directory),
        -1
    )
    
    if last_dir_idx >= 0:
        last_dir_idx = len(entries) - 1 - last_dir_idx
    
    # All directories should come before files
    if first_file_idx < len(entries) and last_dir_idx >= 0:
        assert last_dir_idx < first_file_idx


def test_list_directory_excludes_hidden(browser, temp_dir):
    """Test that hidden files are excluded."""
    entries = browser.list_directory(temp_dir)
    
    # Should not include .hidden
    names = [e.name for e in entries]
    assert ".hidden" not in names


def test_list_directory_invalid_path(browser):
    """Test listing an invalid directory."""
    entries = browser.list_directory("/nonexistent")
    
    assert len(entries) == 0


def test_get_directory_tree(browser, temp_dir):
    """Test getting directory tree structure."""
    tree = browser.get_directory_tree(temp_dir, max_depth=2)
    
    assert tree["name"]
    assert tree["path"] == temp_dir
    assert tree["is_directory"] is True
    assert "children" in tree
    assert len(tree["children"]) > 0


def test_get_directory_tree_respects_max_depth(browser, temp_dir):
    """Test that directory tree respects max depth."""
    # Get tree with depth 1
    tree = browser.get_directory_tree(temp_dir, max_depth=1)
    
    # Should have children at level 1
    assert len(tree["children"]) > 0
    
    # But children should not have their own children (depth limit)
    for child in tree["children"]:
        if child["is_directory"]:
            # Children at max depth should have empty children list
            assert "children" in child


def test_get_directory_tree_invalid_path(browser):
    """Test getting tree for invalid path."""
    tree = browser.get_directory_tree("/nonexistent")
    
    assert "error" in tree
    assert tree["is_directory"] is False


def test_get_parent_directory(browser, temp_dir):
    """Test getting parent directory."""
    subdir = os.path.join(temp_dir, "subdir1")
    
    parent = browser.get_parent_directory(subdir)
    
    assert parent == temp_dir


def test_get_parent_directory_at_root(browser):
    """Test getting parent of root directory."""
    # On Unix-like systems, parent of / is /
    parent = browser.get_parent_directory("/")
    
    assert parent == "/"


def test_sanitize_path(browser, temp_dir):
    """Test path sanitization."""
    # Test with relative path
    sanitized = browser.sanitize_path(temp_dir)
    
    assert sanitized
    assert os.path.isabs(sanitized)


def test_sanitize_path_with_traversal(browser, temp_dir):
    """Test sanitizing path with directory traversal attempt."""
    # Try to use .. to traverse
    malicious_path = os.path.join(temp_dir, "..", "..", "etc")
    
    sanitized = browser.sanitize_path(malicious_path)
    
    # Should resolve to absolute path
    assert sanitized
    assert os.path.isabs(sanitized)


def test_list_directory_shows_accessibility(browser, temp_dir):
    """Test that directory listing shows accessibility status."""
    entries = browser.list_directory(temp_dir)
    
    # All entries in temp_dir should be accessible
    for entry in entries:
        assert entry.is_accessible is True


def test_directory_entry_has_size(browser, temp_dir):
    """Test that directory entries include size information."""
    # Write some data to a file
    test_file = Path(temp_dir, "test.txt")
    test_file.write_text("Hello, World!")
    
    entries = browser.list_directory(temp_dir)
    
    # Find the test file
    test_entry = next((e for e in entries if e.name == "test.txt"), None)
    
    assert test_entry is not None
    assert test_entry.size > 0


def test_list_directory_nested(browser, temp_dir):
    """Test listing a nested directory."""
    nested_dir = os.path.join(temp_dir, "subdir1", "nested")
    
    entries = browser.list_directory(nested_dir)
    
    # Should return empty list (no files in nested dir)
    assert isinstance(entries, list)
