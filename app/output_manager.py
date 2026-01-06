"""Output Directory Manager for handling output paths and structure."""

import os
from pathlib import Path
from typing import Tuple


class OutputDirectoryManager:
    """Manages output directory creation and path generation."""
    
    def __init__(self, base_data_dir: str = "data"):
        """
        Initialize OutputDirectoryManager.
        
        Args:
            base_data_dir: Base directory for application data (fallback for output)
        """
        self.base_data_dir = Path(base_data_dir)
    
    def generate_output_path(
        self,
        parent_dir: str,
        suffix: str = "_compressed",
    ) -> str:
        """
        Generate output directory path with conflict resolution and permission fallback.
        
        Args:
            parent_dir: Parent directory path
            suffix: Suffix to append to directory name
            
        Returns:
            Output directory path (unique if conflicts exist)
        """
        parent_path = Path(parent_dir).resolve()
        parent_name = parent_path.name
        parent_parent = parent_path.parent
        
        # Check if we have write permission in the parent's parent directory
        # In Docker, input might be in /images, and we try to create /images_compressed
        # meaning we need write permission in /.
        if not os.access(parent_parent, os.W_OK):
            # Fallback to base_data_dir/output
            output_root = self.base_data_dir / "output"
            output_root.mkdir(parents=True, exist_ok=True)
            output_path = output_root / f"{parent_name}{suffix}"
        else:
            # Generate base output path as sibling
            output_name = f"{parent_name}{suffix}"
            output_path = parent_parent / output_name
        
        # Handle naming conflicts
        if output_path.exists():
            counter = 1
            base_output_name = output_path.name
            output_root = output_path.parent
            while True:
                new_name = f"{base_output_name}_{counter}"
                new_path = output_root / new_name
                if not new_path.exists():
                    output_path = new_path
                    break
                counter += 1
        
        return str(output_path)
    
    def create_mirror_structure(
        self,
        relative_path: str,
        output_root: str,
    ) -> str:
        """
        Create subdirectory in output tree.
        
        Args:
            relative_path: Relative path from input root
            output_root: Output root directory
            
        Returns:
            Full path to created directory
        """
        # Get the directory part of the relative path
        relative_dir = Path(relative_path).parent
        
        # Create full output directory path
        output_dir = Path(output_root) / relative_dir
        
        # Create directory if it doesn't exist
        output_dir.mkdir(parents=True, exist_ok=True)
        
        return str(output_dir)
    
    def validate_output_path(
        self,
        input_path: str,
        output_path: str,
    ) -> Tuple[bool, str]:
        """
        Ensure output doesn't overlap with input.
        
        Args:
            input_path: Input directory path
            output_path: Output directory path
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        input_path_obj = Path(input_path).resolve()
        output_path_obj = Path(output_path).resolve()
        
        # Check if they are the same
        if input_path_obj == output_path_obj:
            return False, "Input and output directories cannot be the same"
        
        # Check if output is inside input
        try:
            output_path_obj.relative_to(input_path_obj)
            return False, "Output directory cannot be inside input directory"
        except ValueError:
            pass  # Not a subdirectory, which is good
        
        # Check if input is inside output
        try:
            input_path_obj.relative_to(output_path_obj)
            return False, "Input directory cannot be inside output directory"
        except ValueError:
            pass  # Not a subdirectory, which is good
        
        return True, ""
    
    def get_output_file_path(
        self,
        relative_path: str,
        output_root: str,
    ) -> str:
        """
        Get full output file path for a given relative path.
        
        Args:
            relative_path: Relative path from input root
            output_root: Output root directory
            
        Returns:
            Full output file path
        """
        return str(Path(output_root) / relative_path)
    
    def ensure_parent_directories_exist(self, file_path: str) -> None:
        """
        Ensure all parent directories exist for a file path.
        
        Args:
            file_path: Full path to the file
        """
        Path(file_path).parent.mkdir(parents=True, exist_ok=True)
