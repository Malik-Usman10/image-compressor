"""Test project setup and dependencies."""

import pytest


def test_fastapi_import():
    """Test that FastAPI can be imported."""
    import fastapi
    assert fastapi is not None


def test_uvicorn_import():
    """Test that Uvicorn can be imported."""
    import uvicorn
    assert uvicorn is not None


def test_jinja2_import():
    """Test that Jinja2 can be imported."""
    import jinja2
    assert jinja2 is not None


def test_pillow_import():
    """Test that Pillow can be imported."""
    from PIL import Image
    assert Image is not None


def test_aiosqlite_import():
    """Test that aiosqlite can be imported."""
    import aiosqlite
    assert aiosqlite is not None


def test_hypothesis_import():
    """Test that Hypothesis can be imported."""
    import hypothesis
    assert hypothesis is not None


def test_pytest_import():
    """Test that pytest can be imported."""
    import pytest
    assert pytest is not None


def test_directory_structure():
    """Test that required directories exist."""
    import os
    
    assert os.path.exists("app"), "app/ directory should exist"
    assert os.path.exists("tests"), "tests/ directory should exist"
    assert os.path.exists("templates"), "templates/ directory should exist"
    assert os.path.exists("static"), "static/ directory should exist"
    assert os.path.exists("tests/unit"), "tests/unit/ directory should exist"
    assert os.path.exists("tests/property"), "tests/property/ directory should exist"
    assert os.path.exists("tests/integration"), "tests/integration/ directory should exist"
