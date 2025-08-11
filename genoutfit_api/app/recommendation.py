import asyncio
import json
import os
from fastapi import APIRouter, Depends, HTTPException, Form
from pydantic import BaseModel, Field
from typing import List, Dict, Optional
from uuid import UUID
from datetime import datetime
from elasticsearch import Elasticsearch
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from enum import Enum

from utilities.llm_client import get_llm_client
from utilities.weather_forecast import get_weather_forecast
from utilities import database
from utilities.logger_config import logger
from utilities.auth import get_current_user_uuid

router = APIRouter()

class RecommendationItem(BaseModel):
    item_type: str
    image_url: str
    style: str
    color: List[str]
    pattern: str
    material: List[str]

class Outfit(BaseModel):
    outfit_id: str
    recommendation_reason: str
    items: List[RecommendationItem]

class ResponseType(str, Enum):
    recommendation = "recommendation"
    conversation = "conversation"

class RecommendationResponse(BaseModel):
    type: ResponseType = Field(default=ResponseType.recommendation, description="Type of the response")
    overall_summary: str = Field(description="Overall summary of the recommendation")
    outfits: Optional[List[Outfit]] = Field(
        default=None,
        description="List of recommended outfits",
        min_items=1,
        max_items=3
    )

class RecommendationRequest(BaseModel):
    user_query: str = Field(description="User's query for outfit recommendation")


@router.post("/recommendation", response_model=RecommendationResponse,  dependencies=[Depends(get_current_user_uuid)])
async def recommend_outfits(user_uuid: str = Depends(get_current_user_uuid),
                            user_query: str = Form(..., description="User's query for outfit recommendation"),
                            es_client: Elasticsearch = Depends(database.get_es_client)):
    """
    Recommends outfits based on user query, location, time, and weather conditions.
    """
    try:
        

        # 1. Analyze user request using LLM
        analysis_result = await analyze_user_request(user_query)
        if isinstance(analysis_result, str):
            response = RecommendationResponse(type = ResponseType.conversation, overall_summary = analysis_result, outfits=[])
            return response

        # 2. Get weather forecast (dummy implementation for now)
        location = analysis_result.get("location", None)  # Extract location from analysis
        date = analysis_result.get("date", datetime.today().strftime('%Y-%m-%d'))  # Extract date from analysis
        time_period = analysis_result.get("time_period", None)  # Extract time from analysis
        occasion = analysis_result.get("occasion", None)  # Extract occasion from analysis
        overall_style = analysis_result.get("overall_style", None)  # Extract overall style from analysis
        datetime_obj = datetime.strptime(date, '%Y-%m-%d')
        
        
        
        weather_forecast = get_weather_forecast(location, datetime_obj)
        

        # 3. RAG with Elasticsearch to find suitable outfits
        recommendations = await get_rag_recommendations(user_uuid, analysis_result, weather_forecast, es_client)

        return recommendations

    except Exception as e:
        logger.error(f"Recommendation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def analyze_user_request(user_query: str) -> Dict | str:
    """
    Analyzes the user's request using a language model to extract relevant information.
    """
    try:
        llm = get_llm_client(temperature=0.3)  # Specify temperature here
        prompt_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'ask_parser_sys_prompt.txt')
        with open(prompt_path, "r") as f:
            system_prompt = f.read()

        # Combine the system prompt and user query into a single string
        prompt = f"{system_prompt}\n今天是{datetime.today()}\n{user_query}"

        logger.info("Sending user query for analysis: %s", user_query)
        response = await asyncio.to_thread(llm.invoke, prompt)  # Pass the combined prompt directly
        logger.info("Received analysis response: %s", response.content)            
        # Assuming the response is a JSON string, parse it
        if "json" in response.content:
            analysis_content = response.content.strip().replace("```json", "").replace("```", "").strip()
            return json.loads(analysis_content)
        else:
            return response.content
        
    except Exception as e:
        logger.error("User request analysis failed: %s{e}")
        raise

async def get_rag_recommendations(user_id: UUID, analysis_result: Dict, weather_forecast: Dict, es_client: Elasticsearch) -> RecommendationResponse:
    """
    Retrieves outfit recommendations using RAG based on analysis and weather.
    """
    try:
        with open("genoutfit_api/static/recommend_sys_prompt.txt", "r") as f:
            system_prompt = f.read()

        # Dummy implementation for now - replace with actual RAG logic
        outfit1 = {
            "outfit_id": "outfit_1",
            "recommendation_reason": "Dummy outfit 1",
            "items": [
                {"item_type": "top", "image_url": "url1", "style": "style1", "color": ["red"], "pattern": "pattern1", "material": ["cotton"]}
            ]
        }
        outfit2 = {
            "outfit_id": "outfit_2",
            "recommendation_reason": "Dummy outfit 2",
            "items": [
                {"item_type": "bottom", "image_url": "url2", "style": "style2", "color": ["blue"], "pattern": "pattern2", "material": ["denim"]}
            ]
        }
        outfit3 = {
            "outfit_id": "outfit_3",
            "recommendation_reason": "Dummy outfit 3",
            "items": [
                {"item_type": "dress", "image_url": "url3", "style": "style3", "color": ["green"], "pattern": "pattern3", "material": ["silk"]}
            ]
        }

        recommendations = RecommendationResponse(
            overall_summary="Dummy summary",
            outfits=[Outfit(**outfit1), Outfit(**outfit2), Outfit(**outfit3)]
        )
        return recommendations
    except Exception as e:
        logger.error(f"RAG recommendation failed: {e}")
        raise