"""Compression Engine for image processing."""

from pathlib import Path
from typing import Optional
from PIL import Image, ImageFile
import os

from app.models import CompressionResult


# Allow loading of truncated images
ImageFile.LOAD_TRUNCATED_IMAGES = True


class CompressionEngine:
    """Handles image compression using Pillow."""
    
    def __init__(self):
        """Initialize CompressionEngine."""
        pass
    
    def get_image_format(self, file_path: str) -> Optional[str]:
        """
        Detect image format from file.
        
        Args:
            file_path: Path to the image file
            
        Returns:
            Image format (JPEG, PNG, WEBP) or None if cannot be determined
        """
        try:
            with Image.open(file_path) as img:
                return img.format
        except Exception:
            return None
    
    def validate_image(self, file_path: str) -> bool:
        """
        Check if file is a valid image.
        
        Args:
            file_path: Path to the image file
            
        Returns:
            True if file is a valid image
        """
        try:
            with Image.open(file_path) as img:
                img.verify()
            return True
        except Exception:
            return False
    
    def compress_image(
        self,
        input_path: str,
        output_path: str,
        quality: int,
    ) -> CompressionResult:
        """
        Compress single image file.
        
        Args:
            input_path: Path to input image
            output_path: Path to output image
            quality: Compression quality (1-100)
            
        Returns:
            CompressionResult with success status and statistics
        """
        try:
            # Get input file size
            input_size = os.path.getsize(input_path)
            
            # Open and process image
            with Image.open(input_path) as img:
                # Get original format
                original_format = img.format
                
                # Determine target format based on output path extension
                ext = Path(output_path).suffix.lower()
                target_format = None
                if ext in ['.jpg', '.jpeg']:
                    target_format = 'JPEG'
                elif ext == '.png':
                    target_format = 'PNG'
                elif ext == '.webp':
                    target_format = 'WEBP'
                
                # Use target format if original format is not determined
                if not original_format:
                    original_format = target_format
                
                # Convert RGBA to RGB for JPEG
                if (original_format == 'JPEG' or target_format == 'JPEG') and img.mode in ('RGBA', 'LA', 'P'):
                    # Create white background
                    rgb_img = Image.new('RGB', img.size, (255, 255, 255))
                    if img.mode == 'P':
                        img = img.convert('RGBA')
                    
                    # If it has an alpha channel, use it as a mask
                    if img.mode in ('RGBA', 'LA'):
                        rgb_img.paste(img, mask=img.split()[-1])
                    else:
                        rgb_img.paste(img)
                    img = rgb_img
                    original_format = 'JPEG' # Force JPEG if we converted for it
                elif img.mode not in ('RGB', 'RGBA', 'L'):
                    # Convert other modes to RGB
                    img = img.convert('RGB')
                
                # Extract EXIF data for preservation
                exif_data = img.info.get('exif', None)
                
                # Ensure output directory exists
                Path(output_path).parent.mkdir(parents=True, exist_ok=True)
                
                # Compress based on format
                if original_format == 'JPEG' or Path(input_path).suffix.lower() in ['.jpg', '.jpeg']:
                    # JPEG compression
                    save_kwargs = {
                        'format': 'JPEG',
                        'quality': quality,
                        'optimize': True,
                        'progressive': True,
                    }
                    if exif_data:
                        save_kwargs['exif'] = exif_data
                    
                    img.save(output_path, **save_kwargs)
                
                elif original_format == 'PNG' or Path(input_path).suffix.lower() == '.png':
                    # PNG compression
                    save_kwargs = {
                        'format': 'PNG',
                        'optimize': True,
                        'compress_level': 9,
                    }
                    if exif_data:
                        save_kwargs['exif'] = exif_data
                    
                    img.save(output_path, **save_kwargs)
                
                elif original_format == 'WEBP' or Path(input_path).suffix.lower() == '.webp':
                    # WebP compression
                    save_kwargs = {
                        'format': 'WEBP',
                        'quality': quality,
                        'method': 6,  # Best compression
                    }
                    if exif_data:
                        save_kwargs['exif'] = exif_data
                    
                    img.save(output_path, **save_kwargs)
                
                else:
                    # Unsupported format
                    return CompressionResult(
                        success=False,
                        input_size=input_size,
                        output_size=0,
                        compression_ratio=0.0,
                        error=f"Unsupported image format: {original_format}",
                    )
            
            # Get output file size
            output_size = os.path.getsize(output_path)
            compression_ratio = output_size / input_size if input_size > 0 else 0.0
            
            return CompressionResult(
                success=True,
                input_size=input_size,
                output_size=output_size,
                compression_ratio=compression_ratio,
                error=None,
            )
        
        except FileNotFoundError as e:
            return CompressionResult(
                success=False,
                input_size=0,
                output_size=0,
                compression_ratio=0.0,
                error=f"File not found: {str(e)}",
            )
        
        except PermissionError as e:
            return CompressionResult(
                success=False,
                input_size=0,
                output_size=0,
                compression_ratio=0.0,
                error=f"Permission denied: {str(e)}",
            )
        
        except OSError as e:
            return CompressionResult(
                success=False,
                input_size=0,
                output_size=0,
                compression_ratio=0.0,
                error=f"OS error: {str(e)}",
            )
        
        except Exception as e:
            return CompressionResult(
                success=False,
                input_size=0,
                output_size=0,
                compression_ratio=0.0,
                error=f"Compression failed: {str(e)}",
            )
