import asyncio
import json
import os
from typing import Dict, List, Optional
from datetime import datetime
from pydantic import BaseModel

from utilities.llm_client import get_llm_client
from utilities.logger_config import logger

_weather_forecast_prompt = None

def get_weather_forecast_prompt():
    global _weather_forecast_prompt
    if _weather_forecast_prompt is None:
        prompt_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'weather_forecast_sys_prompt.txt')
        try:
            with open(prompt_path, "r", encoding="utf-8") as f:
                _weather_forecast_prompt = f.read()
        except FileNotFoundError:
            logger.error(f"Prompt file not found at {prompt_path}")
            raise FileNotFoundError(f"Weather forecast prompt file not found at {prompt_path}")
    return _weather_forecast_prompt

class ForecastItem(BaseModel):
    time_period: str
    weather_condition: str
    temperature_range: str
    rain_probability: str
    advice: str

class WeatherForecast(BaseModel):
    location: str
    date: str
    summary: str
    forecast: List[ForecastItem]

async def get_weather_forecast(location: str, date: datetime) -> WeatherForecast | None :
    """
    使用 LangChain 和 Gemini API 獲取天氣預報。
    """
    try:
        llm = get_llm_client(temperature=0.2)  # Adjust temperature as needed
        system_prompt = get_weather_forecast_prompt()

        date_str = date.strftime("%Y-%m-%d")
        prompt = f"{system_prompt}\n地點：{location}\n日期：{date_str}"

        logger.info("Sending weather forecast request for location: %s, date: %s", location, date_str)
        response = await asyncio.to_thread(llm.invoke, prompt)
        logger.debug("Received weather forecast response: %s", response.content)

        # Parse the JSON response
        try:
            response_content = response.content.strip()
            if not response_content:
                logger.warning("Received empty response from LLM.")
                return None

            if "```json" in response_content:
                response_content = response_content.replace("```json", "").replace("```", "").strip()

            weather_data = json.loads(response_content)
            forecast_items = [ForecastItem(**item) for item in weather_data.get("forecast", [])]
            return WeatherForecast(
                location=weather_data["location"],
                date=weather_data["date"],
                summary=weather_data["summary"],
                forecast=forecast_items,
            )
        except json.JSONDecodeError as e:
            logger.error("Failed to decode JSON response: %s", e)
            logger.error("Response content: %s", response.content)
            # Create default ForecastItems
            default_forecast = [
                ForecastItem(time_period="早上", weather_condition="無法取得天氣資訊", temperature_range="N/A", rain_probability="N/A", advice="N/A"),
                ForecastItem(time_period="下午", weather_condition="無法取得天氣資訊", temperature_range="N/A", rain_probability="N/A", advice="N/A"),
                ForecastItem(time_period="晚上", weather_condition="無法取得天氣資訊", temperature_range="N/A", rain_probability="N/A", advice="N/A"),
            ]
            return None
    except Exception as e:
        logger.error("Weather forecast retrieval failed: %s", e)
        # Create default ForecastItems
        default_forecast = [
            ForecastItem(time_period="早上", weather_condition="無法取得天氣資訊", temperature_range="N/A", rain_probability="N/A", advice="N/A"),
            ForecastItem(time_period="下午", weather_condition="無法取得天氣資訊", temperature_range="N/A", rain_probability="N/A", advice="N/A"),
            ForecastItem(time_period="晚上", weather_condition="無法取得天氣資訊", temperature_range="N/A", rain_probability="N/A", advice="N/A"),
        ]
        return None