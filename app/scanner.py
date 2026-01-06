"""Directory Scanner for discovering image files."""

import os
from pathlib import Path
from typing import Set

from app.models import ImageFile, ScanResult


class DirectoryScanner:
    """Scans directories recursively to discover image files."""
    
    # Supported image extensions (case-insensitive)
    SUPPORTED_EXTENSIONS: Set[str] = {'.jpg', '.jpeg', '.png', '.webp'}
    
    def __init__(self):
        """Initialize DirectoryScanner."""
        pass
    
    def is_image_file(self, filename: str) -> bool:
        """
        Check if file is a supported image format.
        
        Args:
            filename: Name or path of the file
            
        Returns:
            True if file has a supported image extension
        """
        ext = Path(filename).suffix.lower()
        return ext in self.SUPPORTED_EXTENSIONS
    
    def get_relative_path(self, file_path: str, root_path: str) -> str:
        """
        Get relative path from root for mirroring.
        
        Args:
            file_path: Absolute path to the file
            root_path: Root directory path
            
        Returns:
            Relative path from root
        """
        file_path_obj = Path(file_path).resolve()
        root_path_obj = Path(root_path).resolve()
        
        try:
            return str(file_path_obj.relative_to(root_path_obj))
        except ValueError:
            # If file is not under root, return the filename
            return file_path_obj.name
    
    def scan_directory(self, root_path: str) -> ScanResult:
        """
        Recursively scan directory for images.
        
        Args:
            root_path: Root directory to scan
            
        Returns:
            ScanResult with file list and statistics
        """
        root_path_obj = Path(root_path).resolve()
        
        if not root_path_obj.exists():
            return ScanResult(
                total_images=0,
                image_files=[],
                total_size_bytes=0,
                errors=[f"Directory does not exist: {root_path}"],
            )
        
        if not root_path_obj.is_dir():
            return ScanResult(
                total_images=0,
                image_files=[],
                total_size_bytes=0,
                errors=[f"Path is not a directory: {root_path}"],
            )
        
        image_files = []
        total_size = 0
        errors = []
        
        # Walk through directory tree
        for dirpath, dirnames, filenames in os.walk(root_path_obj):
            # Filter out hidden directories
            dirnames[:] = [d for d in dirnames if not d.startswith('.')]
            
            for filename in filenames:
                # Skip hidden files
                if filename.startswith('.'):
                    continue
                
                # Check if it's an image file
                if not self.is_image_file(filename):
                    continue
                
                file_path = Path(dirpath) / filename
                
                try:
                    # Get file stats
                    stat = file_path.stat()
                    size_bytes = stat.st_size
                    
                    # Get relative path
                    relative_path = self.get_relative_path(
                        str(file_path),
                        str(root_path_obj)
                    )
                    
                    # Get extension
                    extension = file_path.suffix.lower().lstrip('.')
                    
                    # Create ImageFile object
                    image_file = ImageFile(
                        absolute_path=str(file_path),
                        relative_path=relative_path,
                        size_bytes=size_bytes,
                        extension=extension,
                    )
                    
                    image_files.append(image_file)
                    total_size += size_bytes
                    
                except PermissionError as e:
                    errors.append(f"Permission denied: {file_path}")
                except OSError as e:
                    errors.append(f"Error accessing {file_path}: {str(e)}")
        
        return ScanResult(
            total_images=len(image_files),
            image_files=image_files,
            total_size_bytes=total_size,
            errors=errors,
        )
