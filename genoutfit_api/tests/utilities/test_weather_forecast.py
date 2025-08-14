import pytest
from unittest.mock import patch
from datetime import datetime, timedelta
from genoutfit_api.utilities.weather_forecast import get_weather_forecast, get_weather_forecast_prompt
from genoutfit_api.utilities.config import settings
import os

@pytest.fixture
def mock_llm_client():
    with patch("genoutfit_api.utilities.weather_forecast.get_llm_client") as mock:
        yield mock

@pytest.mark.asyncio
async def test_get_weather_forecast_success(mock_llm_client):
    """
    Test successful weather forecast retrieval.
    """
    mock_llm_client.return_value.invoke.return_value.content = """
    {
      "location": "台北市",
      "date": "2024-01-01",
      "summary": "晴朗",
      "forecast": [
        {
          "time_period": "早上",
          "weather_condition": "晴朗",
          "temperature_range": "20-25",
          "rain_probability": "0%",
          "advice": "適合戶外活動"
        },
        {
          "time_period": "下午",
          "weather_condition": "晴朗",
          "temperature_range": "25-30",
          "rain_probability": "0%",
          "advice": "適合戶外活動"
        },
        {
          "time_period": "晚上",
          "weather_condition": "晴朗",
          "temperature_range": "20-25",
          "rain_probability": "0%",
          "advice": "適合戶外活動"
        }
      ]
    }
    """

    location = "台北市"
    date = datetime(2024, 1, 1)
    weather_forecast = await get_weather_forecast(location, date)

    assert weather_forecast["location"] == location
    assert weather_forecast["date"] == "2024-01-01"
    assert weather_forecast["summary"] == "晴朗"
    assert len(weather_forecast["forecast"]) == 3

@pytest.mark.asyncio
async def test_get_weather_forecast_failure(mock_llm_client):
    """
    Test weather forecast retrieval failure (e.g., invalid JSON response).
    """
    mock_llm_client.return_value.invoke.return_value.content = "Invalid JSON"

    location = "台北市"
    date = datetime(2024, 1, 1)
    weather_forecast = await get_weather_forecast(location, date)

    assert weather_forecast["location"] == location
    assert weather_forecast["date"] == "2024-01-01"
    assert weather_forecast["summary"] == "無法取得天氣資訊"
    assert weather_forecast["forecast"] == []

def test_get_weather_forecast_prompt():
    """
    Test successful weather forecast prompt retrieval.
    """
    prompt = get_weather_forecast_prompt()
    assert isinstance(prompt, str)
    assert "你是一位專業的天氣預報員" in prompt

@pytest.mark.asyncio
@pytest.mark.skipif(not settings.GEMINI_API_KEY, reason="GEMINI_API_KEY not set")
async def test_get_weather_forecast_real_gemini():
    """
    Test weather forecast retrieval using the real Gemini API.
    """
    location = "台北市"
    date = datetime.today() + timedelta(days=1)
    weather_forecast = await get_weather_forecast(location, date)

    assert isinstance(weather_forecast, dict)
    assert "location" in weather_forecast
    assert "date" in weather_forecast
    assert "summary" in weather_forecast
    assert "forecast" in weather_forecast
    assert weather_forecast["location"] == location
    assert weather_forecast["date"] == date.strftime("%Y-%m-%d")

