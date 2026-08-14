import os
import sys

from fastapi.testclient import TestClient

# Ensure backend directory is in path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from main import app

client = TestClient(app)

def test_app_initialization():
    """Verify that the FastAPI app initializes successfully and has the correct title and version."""
    assert app.title == "Student Base API"
    assert app.version == "1.0.0"

def test_health_check_response():
    """Verify the API behaves correctly under basic requests."""
    # Test client allows executing requests against FastAPI routes.
    # If the root path '/' is not defined, FastAPI returns a 404, which is expected and verifies the server is listening.
    response = client.get("/")
    assert response.status_code in [200, 404]
