"""Directory Browser for filesystem navigation."""

import os
from pathlib import Path
from typing import Tuple
from dataclasses import dataclass


@dataclass
class DirectoryEntry:
    """Represents a file or directory entry."""
    name: str
    path: str
    is_directory: bool
    size: int = 0
    is_accessible: bool = True


class DirectoryBrowser:
    """Handles directory browsing and validation."""
    
    def __init__(self):
        """Initialize DirectoryBrowser."""
        pass
    
    def validate_path(self, path: str) -> Tuple[bool, str]:
        """
        Validate path exists and is accessible.
        
        Args:
            path: Path to validate
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not path:
            return False, "Path cannot be empty"
        
        # Sanitize path to prevent directory traversal
        try:
            path_obj = Path(path).resolve()
        except (ValueError, OSError) as e:
            return False, f"Invalid path: {str(e)}"
        
        # Check if path exists
        if not path_obj.exists():
            return False, f"Path does not exist: {path}"
        
        # Check if it's a directory
        if not path_obj.is_dir():
            return False, f"Path is not a directory: {path}"
        
        # Check if accessible
        if not os.access(path_obj, os.R_OK):
            return False, f"Path is not accessible: {path}"
        
        return True, ""
    
    def list_directory(self, path: str) -> list[DirectoryEntry]:
        """
        List immediate children of directory.
        
        Args:
            path: Directory path to list
            
        Returns:
            List of directory entries
        """
        # Validate path first
        is_valid, error = self.validate_path(path)
        if not is_valid:
            return []
        
        path_obj = Path(path).resolve()
        entries = []
        
        try:
            for item in path_obj.iterdir():
                # Skip hidden files/directories
                if item.name.startswith('.'):
                    continue
                
                try:
                    is_dir = item.is_dir()
                    size = 0 if is_dir else item.stat().st_size
                    
                    entry = DirectoryEntry(
                        name=item.name,
                        path=str(item),
                        is_directory=is_dir,
                        size=size,
                        is_accessible=os.access(item, os.R_OK),
                    )
                    entries.append(entry)
                    
                except (PermissionError, OSError):
                    # Add entry but mark as not accessible
                    entry = DirectoryEntry(
                        name=item.name,
                        path=str(item),
                        is_directory=False,
                        size=0,
                        is_accessible=False,
                    )
                    entries.append(entry)
        
        except PermissionError:
            return []
        
        # Sort: directories first, then by name
        entries.sort(key=lambda e: (not e.is_directory, e.name.lower()))
        
        return entries
    
    def get_directory_tree(
        self,
        path: str,
        max_depth: int = 3,
    ) -> dict:
        """
        Get directory tree structure for UI.
        
        Args:
            path: Root directory path
            max_depth: Maximum depth to traverse
            
        Returns:
            Nested dict representing directory hierarchy
        """
        # Validate path
        is_valid, error = self.validate_path(path)
        if not is_valid:
            return {
                "name": Path(path).name or path,
                "path": path,
                "is_directory": False,
                "error": error,
                "children": [],
            }
        
        return self._build_tree(path, max_depth, 0)
    
    def _build_tree(
        self,
        path: str,
        max_depth: int,
        current_depth: int,
    ) -> dict:
        """
        Recursively build directory tree.
        
        Args:
            path: Current directory path
            max_depth: Maximum depth to traverse
            current_depth: Current depth level
            
        Returns:
            Dict representing directory node
        """
        path_obj = Path(path).resolve()
        
        node = {
            "name": path_obj.name or str(path_obj),
            "path": str(path_obj),
            "is_directory": True,
            "children": [],
        }
        
        # Stop if max depth reached
        if current_depth >= max_depth:
            return node
        
        # List children
        try:
            for item in path_obj.iterdir():
                # Skip hidden items
                if item.name.startswith('.'):
                    continue
                
                if item.is_dir():
                    # Recursively build subtree
                    try:
                        child_node = self._build_tree(
                            str(item),
                            max_depth,
                            current_depth + 1,
                        )
                        node["children"].append(child_node)
                    except (PermissionError, OSError):
                        # Add node but don't traverse
                        node["children"].append({
                            "name": item.name,
                            "path": str(item),
                            "is_directory": True,
                            "error": "Permission denied",
                            "children": [],
                        })
        
        except (PermissionError, OSError):
            node["error"] = "Permission denied"
        
        # Sort children
        node["children"].sort(key=lambda n: n["name"].lower())
        
        return node
    
    def get_parent_directory(self, path: str) -> str:
        """
        Get parent directory of given path.
        
        Args:
            path: Directory path
            
        Returns:
            Parent directory path
        """
        path_obj = Path(path).resolve()
        parent = path_obj.parent
        
        # Don't go above root
        if parent == path_obj:
            return str(path_obj)
        
        return str(parent)
    
    def sanitize_path(self, path: str) -> str:
        """
        Sanitize path to prevent directory traversal attacks.
        
        Args:
            path: Path to sanitize
            
        Returns:
            Sanitized path
        """
        try:
            # Resolve to absolute path
            path_obj = Path(path).resolve()
            return str(path_obj)
        except (ValueError, OSError):
            return ""
