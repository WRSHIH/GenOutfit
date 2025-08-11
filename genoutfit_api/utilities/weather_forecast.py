import asyncio
import json
import os
from typing import Dict
from datetime import datetime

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

async def get_weather_forecast(location: str, date: datetime) -> Dict:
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
        logger.info("Received weather forecast response: %s", response.content)

        # Parse the JSON response
        try:
            weather_data = json.loads(response.content)
            return weather_data
        except json.JSONDecodeError as e:
            logger.error("Failed to decode JSON response: %s", e)
            logger.error("Response content: %s", response.content)
            return {
                "location": location,
                "date": date_str,
                "summary": "無法取得天氣資訊",
                "forecast": []
            }

    except Exception as e:
        logger.error("Weather forecast retrieval failed: %s", e)
        return {
            "location": location,
            "date": date.strftime("%Y-%m-%d"),
            "summary": "無法取得天氣資訊",
            "forecast": []
        }