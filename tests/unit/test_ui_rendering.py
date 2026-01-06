import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_index_page_loads():
    """Test that the index page loads successfully."""
    response = client.get("/")
    assert response.status_code == 200
    assert "Image Compressor" in response.text
    assert "text/html" in response.headers["content-type"]

def test_index_page_contains_required_elements():
    """Test that the index page contains key UI elements."""
    response = client.get("/")
    html = response.text
    
    # Path input
    assert 'id="pathInput"' in html
    assert 'onclick="validatePath()"' in html
    
    # Quality slider
    assert 'id="qualitySlider"' in html
    assert 'min="1"' in html
    assert 'max="100"' in html
    assert 'value="90"' in html
    
    # Suffix input
    assert 'id="suffixInput"' in html
    assert 'value="_compressed"' in html
    
    # Start button
    assert 'onclick="startJob()"' in html
    
    # Sections (Tabs)
    assert 'id="explorer"' in html
    assert 'id="settings"' in html
    assert 'id="queue"' in html
    assert 'id="history"' in html
    assert 'id="progressSection"' in html

def test_static_files_accessible():
    """Test that CSS and JS files are accessible."""
    css_response = client.get("/static/style.css")
    assert css_response.status_code == 200
    
    js_response = client.get("/static/app.js")
    assert js_response.status_code == 200
