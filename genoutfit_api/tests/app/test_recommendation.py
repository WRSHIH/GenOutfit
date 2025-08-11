import pytest
from fastapi.testclient import TestClient
from genoutfit_api.app.routes import router

from uuid import UUID
from unittest.mock import patch
from elasticsearch import Elasticsearch
from datetime import datetime, timedelta
import os
from genoutfit_api.utilities.config import settings  # Import the settings object

# Create a TestClient instance using the main router
client = TestClient(router)

@pytest.fixture(autouse=True)
def setup_teardown(monkeypatch, tmp_path):
    """
    在每個測試前後執行，自動設定環境並在結束後清理。
    - 使用 monkeypatch 修改設定。
    - 使用 tmp_path 管理臨時檔案。
    """
   
    # 執行測試
    yield
    # 測試結束後，pytest 會自動清理 tmp_path 和 monkeypatch


# Mock Elasticsearch client for testing
@pytest.fixture
def mock_es_client():
    with patch("genoutfit_api.app.recommendation.ClotheDAO.get_es_client") as mock:
        yield mock

@pytest.fixture
def test_user_id():
    return UUID("12345678-1234-5678-1234-567812345678")

@pytest.mark.asyncio
async def test_recommend_endpoint_success(mock_es_client, test_user_id):
    """
    Test successful recommendation endpoint call.
    """
    mock_es_client.return_value = Elasticsearch()

    request_data = {
        "user_id": str(test_user_id),
        "user_query": "I want an outfit for a party in Taipei."
    }

    response = client.post("/api/recommend/recommendation", json=request_data)
    assert response.status_code == 200
    assert "overall_summary" in response.json()
    assert "outfits" in response.json()

@pytest.mark.asyncio
async def test_recommend_endpoint_failure(mock_es_client, test_user_id):
    """
    Test recommendation endpoint call with a failure (e.g., invalid input).
    """
    mock_es_client.return_value = Elasticsearch()

    request_data = {
        "user_id": "invalid-uuid",
        "user_query": "I want an outfit for a party in Taipei."
    }

    response = client.post("/api/recommend/recommendation", json=request_data)
    assert response.status_code == 422

@pytest.mark.asyncio
async def test_analyze_user_request_success():
    """
    Test successful user request analysis with real LLM call.
    """
    from app.recommendation import analyze_user_request

    # Ensure the GEMINI_API_KEY is set in the settings object
    if not settings.GEMINI_API_KEY:
        pytest.skip("GEMINI_API_KEY is not set in .env_run_api, skipping real LLM test.")

    result = await analyze_user_request("我明天早上要去台北世貿開會，要怎麼穿搭？")
    print(result)  # For debugging purposes
    assert "location" in result
    assert "date" in result
    assert "occasion" in result
    assert "time_period" in result
    assert "overall_style" in result
    assert result["location"] in ["臺北市信義區", "台北市信義區", "臺北市", "台北市"]
    assert result["time_period"] == "早上"
    assert result["occasion"] in ("商務", "開會")
    assert result["overall_style"] in ("商務", "專業", "正式", "專業俐落", "專業商務")
    date_str = (datetime.today() + timedelta(days=1)).strftime('%Y-%m-%d')
    assert result["date"] == date_str

@pytest.mark.asyncio
async def test_analyze_user_request_not_outfit():
    """
    Test successful user request analysis with real LLM call.
    """
    from app.recommendation import analyze_user_request

    # Ensure the GEMINI_API_KEY is set in the settings object
    if not settings.GEMINI_API_KEY:
        pytest.skip("GEMINI_API_KEY is not set in .env_run_api, skipping real LLM test.")

    result = await analyze_user_request("我明天早上要去台北世貿開會,要如何去？")
    print(result)  # For debugging purposes
    assert type(result) is str
    assert "專業時尚服飾助理" in result
    assert "穿搭" in result
    

@pytest.mark.asyncio
async def test_get_rag_recommendations():
    """
    Test successful RAG recommendations retrieval.
    """
    from genoutfit_api.app.recommendation import get_rag_recommendations
    from uuid import UUID
    from elasticsearch import Elasticsearch

    user_id = UUID("12345678-1234-5678-1234-567812345678")
    analysis_result = {"location": "Taipei", "time": "now", "occasion": "party"}
    weather_forecast = {"temperature": 25, "condition": "Sunny"}
    es_client = Elasticsearch()

    recommendations = await get_rag_recommendations(user_id, analysis_result, weather_forecast, es_client)
    assert recommendations is not None
    assert len(recommendations.outfits) == 3