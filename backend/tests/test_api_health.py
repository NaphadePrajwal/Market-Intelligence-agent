import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data

def test_analytics_endpoints():
    response = client.get("/api/analytics/overview")
    assert response.status_code == 200
    
    response = client.get("/api/analytics/workflows")
    assert response.status_code == 200
    
    response = client.get("/api/analytics/agents")
    assert response.status_code == 200
    
    response = client.get("/api/analytics/recommendations")
    assert response.status_code == 200

def test_scheduler_endpoints():
    response = client.get("/api/scheduler/")
    assert response.status_code == 200
    
    response = client.get("/api/templates/")
    assert response.status_code == 200

def test_export_endpoints():
    response = client.get("/api/export/history/list")
    assert response.status_code == 200
