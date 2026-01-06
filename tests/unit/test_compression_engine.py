"""Unit tests for CompressionEngine."""

import pytest
import tempfile
import os
from pathlib import Path
from PIL import Image

from app.compression_engine import CompressionEngine


@pytest.fixture
def engine():
    """Create a CompressionEngine instance."""
    return CompressionEngine()


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


def create_test_image(path: str, format: str, size: tuple = (100, 100), mode: str = 'RGB'):
    """Helper to create a test image."""
    img = Image.new(mode, size, color='red')
    img.save(path, format=format)
    return path


def test_validate_image_valid(engine, temp_dir):
    """Test validating a valid image."""
    img_path = os.path.join(temp_dir, "test.jpg")
    create_test_image(img_path, 'JPEG')
    
    assert engine.validate_image(img_path) is True


def test_validate_image_invalid(engine, temp_dir):
    """Test validating an invalid image."""
    # Create a non-image file
    invalid_path = os.path.join(temp_dir, "test.txt")
    Path(invalid_path).write_text("not an image")
    
    assert engine.validate_image(invalid_path) is False


def test_get_image_format_jpeg(engine, temp_dir):
    """Test getting format of JPEG image."""
    img_path = os.path.join(temp_dir, "test.jpg")
    create_test_image(img_path, 'JPEG')
    
    format = engine.get_image_format(img_path)
    assert format == 'JPEG'


def test_get_image_format_png(engine, temp_dir):
    """Test getting format of PNG image."""
    img_path = os.path.join(temp_dir, "test.png")
    create_test_image(img_path, 'PNG')
    
    format = engine.get_image_format(img_path)
    assert format == 'PNG'


def test_get_image_format_webp(engine, temp_dir):
    """Test getting format of WebP image."""
    img_path = os.path.join(temp_dir, "test.webp")
    create_test_image(img_path, 'WEBP')
    
    format = engine.get_image_format(img_path)
    assert format == 'WEBP'


def test_compress_jpeg_image(engine, temp_dir):
    """Test compressing a JPEG image."""
    input_path = os.path.join(temp_dir, "input.jpg")
    output_path = os.path.join(temp_dir, "output.jpg")
    
    create_test_image(input_path, 'JPEG', size=(200, 200))
    
    result = engine.compress_image(input_path, output_path, quality=90)
    
    assert result.success is True
    assert result.error is None
    assert result.input_size > 0
    assert result.output_size > 0
    assert os.path.exists(output_path)
    
    # Verify output is a valid JPEG
    assert engine.get_image_format(output_path) == 'JPEG'


def test_compress_png_image(engine, temp_dir):
    """Test compressing a PNG image."""
    input_path = os.path.join(temp_dir, "input.png")
    output_path = os.path.join(temp_dir, "output.png")
    
    create_test_image(input_path, 'PNG', size=(200, 200))
    
    result = engine.compress_image(input_path, output_path, quality=90)
    
    assert result.success is True
    assert result.error is None
    assert result.input_size > 0
    assert result.output_size > 0
    assert os.path.exists(output_path)
    
    # Verify output is a valid PNG
    assert engine.get_image_format(output_path) == 'PNG'


def test_compress_webp_image(engine, temp_dir):
    """Test compressing a WebP image."""
    input_path = os.path.join(temp_dir, "input.webp")
    output_path = os.path.join(temp_dir, "output.webp")
    
    create_test_image(input_path, 'WEBP', size=(200, 200))
    
    result = engine.compress_image(input_path, output_path, quality=90)
    
    assert result.success is True
    assert result.error is None
    assert result.input_size > 0
    assert result.output_size > 0
    assert os.path.exists(output_path)
    
    # Verify output is a valid WebP
    assert engine.get_image_format(output_path) == 'WEBP'


def test_compress_image_creates_output_directory(engine, temp_dir):
    """Test that compression creates output directory if needed."""
    input_path = os.path.join(temp_dir, "input.jpg")
    output_path = os.path.join(temp_dir, "subdir", "nested", "output.jpg")
    
    create_test_image(input_path, 'JPEG')
    
    result = engine.compress_image(input_path, output_path, quality=90)
    
    assert result.success is True
    assert os.path.exists(output_path)
    assert os.path.exists(os.path.dirname(output_path))


def test_compress_nonexistent_file(engine, temp_dir):
    """Test compressing a non-existent file."""
    input_path = os.path.join(temp_dir, "nonexistent.jpg")
    output_path = os.path.join(temp_dir, "output.jpg")
    
    result = engine.compress_image(input_path, output_path, quality=90)
    
    assert result.success is False
    assert result.error is not None
    assert "not found" in result.error.lower()


def test_compress_corrupted_image(engine, temp_dir):
    """Test compressing a corrupted image file."""
    input_path = os.path.join(temp_dir, "corrupted.jpg")
    output_path = os.path.join(temp_dir, "output.jpg")
    
    # Create a corrupted image file
    Path(input_path).write_bytes(b"not a valid image")
    
    result = engine.compress_image(input_path, output_path, quality=90)
    
    assert result.success is False
    assert result.error is not None


def test_compress_with_different_quality_levels(engine, temp_dir):
    """Test compression with different quality levels."""
    input_path = os.path.join(temp_dir, "input.jpg")
    create_test_image(input_path, 'JPEG', size=(300, 300))
    
    # Compress with high quality
    output_high = os.path.join(temp_dir, "output_high.jpg")
    result_high = engine.compress_image(input_path, output_high, quality=95)
    
    # Compress with low quality
    output_low = os.path.join(temp_dir, "output_low.jpg")
    result_low = engine.compress_image(input_path, output_low, quality=50)
    
    assert result_high.success is True
    assert result_low.success is True
    
    # Lower quality should generally produce smaller files
    # (though not guaranteed for all images)
    assert result_low.output_size <= result_high.output_size * 1.5


def test_compress_very_small_image(engine, temp_dir):
    """Test compressing a very small image (1x1 pixel)."""
    input_path = os.path.join(temp_dir, "tiny.jpg")
    output_path = os.path.join(temp_dir, "tiny_out.jpg")
    
    create_test_image(input_path, 'JPEG', size=(1, 1))
    
    result = engine.compress_image(input_path, output_path, quality=90)
    
    assert result.success is True
    assert os.path.exists(output_path)


def test_compress_rgba_to_jpeg(engine, temp_dir):
    """Test compressing RGBA image to JPEG (should convert to RGB)."""
    input_path = os.path.join(temp_dir, "rgba.png")
    output_path = os.path.join(temp_dir, "output.jpg")
    
    # Create RGBA image
    img = Image.new('RGBA', (100, 100), color=(255, 0, 0, 128))
    img.save(input_path, 'PNG')
    
    result = engine.compress_image(input_path, output_path, quality=90)
    
    assert result.success is True
    assert os.path.exists(output_path)
    
    # Verify output is JPEG
    assert engine.get_image_format(output_path) == 'JPEG'


def test_compression_ratio_calculation(engine, temp_dir):
    """Test that compression ratio is calculated correctly."""
    input_path = os.path.join(temp_dir, "input.jpg")
    output_path = os.path.join(temp_dir, "output.jpg")
    
    create_test_image(input_path, 'JPEG', size=(200, 200))
    
    result = engine.compress_image(input_path, output_path, quality=90)
    
    assert result.success is True
    
    # Verify compression ratio calculation
    expected_ratio = result.output_size / result.input_size
    assert abs(result.compression_ratio - expected_ratio) < 0.001
