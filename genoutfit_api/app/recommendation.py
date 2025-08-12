import asyncio
import json
import os
import datetime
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
from utilities.nine_star import NineStarAnalyzer
from models.user_models import GenderEnum
from utilities.database import get_mongo_db
from fastapi import Depends, HTTPException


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


_recommendation_sys_prompt = None

# 輔助函數：讀取分析提示
def get_recommendation_sys_prompt():
    global _recommendation_sys_prompt
    if _recommendation_sys_prompt is None:
        # 假設此腳本在 app/ 目錄下，提示在 static/ 目錄下
        prompt_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'recommendataion_sys_prompt.txt')
        try:
            with open(prompt_path, 'r', encoding='utf-8') as f:
                _recommendation_sys_prompt = f.read()
        except FileNotFoundError:
            logger.error(f"Prompt file not found at {prompt_path}")
            raise HTTPException(status_code=500, detail="Internal server error: Missing analysis prompt.")
    return _recommendation_sys_prompt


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
        
        lucky_color = get_daily_lucky_color(user_uuid, datetime_obj.date())
        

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
        # Use the singleton to get the system prompt
        # system_prompt_loader = SystemPromptLoader()
        # system_prompt = system_prompt_loader.get_prompt()
        system_prompt = get_recommendation_sys_prompt()


        # Dummy implementation for now - replace with actual RAG logic
        # outfit1 = {
        #     "outfit_id": "outfit_1",
        #     "recommendation_reason": "Dummy outfit 1",
        #     "items": [
        #         {"item_type": "top", "image_url": "url1", "style": "style1", "color": ["red"], "pattern": "pattern1", "material": ["cotton"]}
        #     ]
        # }
        # outfit2 = {
        #     "outfit_id": "outfit_2",
        #     "recommendation_reason": "Dummy outfit 2",
        #     "items": [
        #         {"item_type": "bottom", "image_url": "url2", "style": "style2", "color": ["blue"], "pattern": "pattern2", "material": ["denim"]}
        #     ]
        # }
        # outfit3 = {
        #     "outfit_id": "outfit_3",
        #     "recommendation_reason": "Dummy outfit 3",
        #     "items": [
        #         {"item_type": "dress", "image_url": "url3", "style": "style3", "color": ["green"], "pattern": "pattern3", "material": ["silk"]}
        #     ]
        # }

        recommendations = RecommendationResponse(
            type=ResponseType.recommendation,
            overall_summary="Dummy summary",
            outfits=[Outfit(**outfit1), Outfit(**outfit2), Outfit(**outfit3)]
        )
        return recommendations
    except Exception as e:
        logger.error("RAG recommendation failed: %s", e)
        raise
    
def get_daily_lucky_color(user_uuid: str, date: datetime.date, db = Depends(get_mongo_db)) -> str | None:
    """
    Returns the lucky color for a specific day based on user's profile and Nine Star Astrology.
    """
    try:
        users_collection = db.users
        user_profile = users_collection.find_one({"uuid": user_uuid})

        if not user_profile:
            logger.warning("Profile not found for user UUID: %s", user_uuid)
            return None
        birthday = user_profile.get("birthday")
        gender = user_profile.get("gender")

        if not birthday or not gender:
            logger.warning("Birthday or gender not found for user UUID: %s", user_uuid)
            raise HTTPException(
                status_code=400,
                detail="Birthday and gender are required to get lucky color"
            )

        try:
            birth_year = int(date.fromisoformat(birthday).year)
        except ValueError:
            logger.error("Invalid birthday format: %s for user UUID: %s", birthday, user_uuid)
            return None
        
        analyzer = NineStarAnalyzer()
        gender_mapping = {"male": "男", "female": "女"}
        gender_for_analyzer = gender_mapping.get(gender.lower(), gender)
        logger.info("Analyzing Nine Star for user UUID: %s with %s and %s", user_uuid, birth_year, gender_for_analyzer)
        basic_info = analyzer.get_basic_nine_star_info(birth_year, gender_for_analyzer)
        logger.info("Basic Nine Star info for user UUID %s: %s", user_uuid, basic_info)
        logger.info("Getting daily flying star for date: %s", date)
        daily_star = analyzer.get_daily_flying_star(date)

        # 推薦當日適配顏色
        ming_wuxing = basic_info.get("五行")
        ming_color = basic_info.get("本命九星顏色")
        day_wuxing = daily_star.get("五行")
        day_color = daily_star.get("推薦顏色")
        color_recommend = analyzer.recommend_color(ming_wuxing, ming_color, day_wuxing, day_color)
        if not color_recommend:
            logger.warning("No color recommendation found for user UUID: %s on date: %s", user_uuid, date)
            return None
        else:
            logger.info("Lucky color for user UUID %s on date %s: %s", user_uuid, date, color_recommend.get("推薦顏色"))
        return color_recommend.get("推薦顏色")

    except Exception as e:
        logger.error("Failed to get daily lucky color for user UUID %s on %s, error: %s:", user_uuid, date, e)
        return None