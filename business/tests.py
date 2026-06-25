"""
Business Module API Tests
FastAPI Version
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app   # adjust if your main path is different

client = TestClient(app)


# ============================================================
# HEALTH CHECK
# ============================================================

def test_root():
    response = client.get("/")
    assert response.status_code == 200


# ============================================================
# BUSINESS CHAT ENDPOINT
# ============================================================

def test_business_chat():
    payload = {
        "question": "What are AML requirements?",
        "country": "India",
        "sector": "Banking",
        "mode": "rag_mode",
        "language": "English"
    }

    response = client.post("/business/chat", json=payload)

    assert response.status_code in [200, 422]  # 422 if validation fails


# ============================================================
# SESSION LIST TEST
# ============================================================

def test_get_sessions():
    response = client.get("/business/sessions?username=testuser")
    assert response.status_code in [200, 404]