import asyncio
import json
import os
import datetime
from fastapi import APIRouter, Depends, HTTPException, Form
from pydantic import BaseModel, Field
from typing import List, Dict, Optional
from uuid import UUID
from enum import Enum

from elasticsearch import Elasticsearch
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.chains import RetrievalQA
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_elasticsearch import ElasticsearchStore  # Import from langchain-elasticsearch
from langchain.prompts import PromptTemplate

from utilities.llm_client import get_llm_client
from utilities.weather_forecast import get_weather_forecast, WeatherForecast
from utilities import database
from utilities.logger_config import logger
from utilities.auth import get_current_user_uuid
from utilities.nine_star import NineStarAnalyzer
from utilities.config import settings

from models.user_models import GenderEnum
from utilities.database import get_mongo_db, get_es_client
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
        prompt_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'recommendation_sys_prompt.txt')
        try:
            with open(prompt_path, 'r', encoding='utf-8') as f:
                _recommendation_sys_prompt = f.read()
        except FileNotFoundError:
            logger.error(f"Prompt file not found at {prompt_path}")
            raise HTTPException(status_code=500, detail="Internal server error: Missing analysis prompt.")
    return _recommendation_sys_prompt


class UserQueryAnalysisResult(BaseModel):
    location: Optional[str] = None
    date: Optional[datetime.date] = Field(default_factory=datetime.date.today())
    time_period: Optional[str] = None
    occasion: Optional[str] = None
    overall_style: Optional[str] = None

@router.post("/recommendation", response_model=RecommendationResponse,  dependencies=[Depends(get_current_user_uuid)])
async def recommend_outfits(user_uuid: str = Depends(get_current_user_uuid),
                            user_query: str = Form(..., description="User's query for outfit recommendation"),
                            es_client: Elasticsearch = Depends(database.get_es_client)):
    """
    Recommends outfits based on user query, location, time, and weather conditions.
    """
    try:
        

        # 1. Analyze user request using LLM
        analysis_result_dict = await analyze_user_request(user_query)
        if isinstance(analysis_result_dict, str):
            response = RecommendationResponse(type = ResponseType.conversation, overall_summary = analysis_result_dict, outfits=[])
            return response

        user_query_keys = UserQueryAnalysisResult(**analysis_result_dict)

        # 2. Get weather forecast (dummy implementation for now)
        weather_forecast = None
        if user_query_keys.location and user_query_keys.date:
            weather_forecast = await get_weather_forecast(user_query_keys.location, user_query_keys.date)
        else:
            logger.warning("Location or date not provided in user query, skipping weather forecast.")
        
        lucky_color = None
        if user_query_keys.date:
            lucky_color = await get_daily_lucky_color(user_uuid, user_query_keys.date)
        

        # 3. RAG with Elasticsearch to find suitable outfits
        recommendations = await get_rag_recommendations(user_uuid, user_query_keys, weather_forecast, lucky_color, es_client)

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
        prompt = f"{system_prompt}\n今天是{datetime.date.today()}\n{user_query}"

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
        logger.error("User request analysis failed: %s", e)
        return str(e)  # Return the error message as a string for the API response


from langchain_core.prompts import ChatPromptTemplate
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain.chains import create_retrieval_chain
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

async def get_rag_recommendations(user_id: UUID, query_keys: UserQueryAnalysisResult, weather_forecast: WeatherForecast | None, luck_color: str | None = None, es_client = Depends(get_es_client)) -> RecommendationResponse:
    """
    Retrieves outfit recommendations using RAG based on analysis and weather.
    """
    try:
        # 1. Prepare the query
        query = f"Find outfits suitable for: {query_keys.occasion}, {query_keys.overall_style}. "
        if weather_forecast:
            time_period_temperature = None
            if query_keys.time_period and weather_forecast.forecast:
                for forecast in weather_forecast.forecast:
                    if forecast.time_period == query_keys.time_period:
                        time_period_temperature = forecast.temperature_range
                        break
            if time_period_temperature:
                query += f"Consider the weather: {weather_forecast.summary}, temperature: {time_period_temperature}. "
            else:
                query += f"Consider the weather: {weather_forecast.summary}, temperature: {weather_forecast.forecast[0].temperature_range if weather_forecast.forecast else 'N/A'}. "
        if luck_color:
            query += f"Incorporate the lucky color: {luck_color}. "

        # 2. Retrieve relevant documents from Elasticsearch
        embeddings_model = GoogleGenerativeAIEmbeddings(
            model=settings.GEMINI_EMBEDDING_MODEL,
            google_api_key=settings.GEMINI_API_KEY)

        es_store = ElasticsearchStore(
            es_connection=es_client,
            index_name=str(user_id),
            embedding=embeddings_model,
        )
        retriever = es_store.as_retriever(search_kwargs={"k": 3})

        # 3. Use Langchain Expression Language (LCEL) to build the RAG chain
        llm = get_llm_client()
        system_prompt = get_recommendation_sys_prompt()
        prompt_template = ChatPromptTemplate.from_template(system_prompt)

        # Define the RAG chain using the pipe operator
        rag_chain = (
            {"context": retriever, "query": RunnablePassthrough()}
            | prompt_template
            | llm
            | StrOutputParser()
        )

        # Run the query
        result_json_str = await rag_chain.ainvoke(query)
        logger.info("RAG query result: %s", result_json_str)

        # 4. Format the results into RecommendationResponse
        llm_output = json.loads(result_json_str)

        overall_summary = llm_output.get("overall_summary", "No summary available.")
        outfits_data = llm_output.get("outfits", [])

        # Create Outfit objects from outfits_data
        outfits = []
        for outfit_data in outfits_data[:3]:
            items = []
            for item_data in outfit_data.get("items", []):
                item = RecommendationItem(
                    item_type=item_data["item_type"],
                    image_url=item_data["image_url"],
                    style=item_data["style"],
                    color=item_data["color"],
                    pattern=item_data["pattern"],
                    material=item_data["material"]
                )
                items.append(item)

            outfit = Outfit(
                outfit_id=outfit_data["outfit_id"],
                recommendation_reason=outfit_data["recommendation_reason"],
                items=items
            )
            outfits.append(outfit)

        # Create the RecommendationResponse object
        recommendations = RecommendationResponse(
            type=ResponseType.recommendation,
            overall_summary=overall_summary,
            outfits=outfits
        )

        return recommendations

    except Exception as e:
        logger.error("RAG recommendation failed: %s", e)
        raise



async def get_rag_recommendations_NG(user_id: UUID, query_keys: UserQueryAnalysisResult, weather_forecast: WeatherForecast | None, luck_color: str | None = None, es_client = Depends(get_es_client)) -> RecommendationResponse:
    """
    Retrieves outfit recommendations using RAG based on analysis and weather.
    """
    try:
        # 1. Prepare the query
        query = f"Find outfits suitable for: {query_keys.occasion}, {query_keys.overall_style}. "
        if weather_forecast:
            time_period_temperature = None
            if query_keys.time_period and weather_forecast.forecast:
                for forecast in weather_forecast.forecast:
                    if forecast.time_period == query_keys.time_period:
                        time_period_temperature = forecast.temperature_range
                        break
            if time_period_temperature:
                query += f"Consider the weather: {weather_forecast.summary}, temperature: {time_period_temperature}. "
            else:
                query += f"Consider the weather: {weather_forecast.summary}, temperature: {weather_forecast.forecast[0].temperature_range if weather_forecast.forecast else 'N/A'}. "
        if luck_color:
            query += f"Incorporate the lucky color: {luck_color}. "

        # 2. Retrieve relevant documents from Elasticsearch
        # Initialize embedding model
        embeddings_model = GoogleGenerativeAIEmbeddings(
            model=settings.GEMINI_EMBEDDING_MODEL,
            google_api_key=settings.GEMINI_API_KEY)

        # Use ElasticsearchStore to connect to Elasticsearch
        es_store = ElasticsearchStore(
            es_connection=es_client,
            index_name=str(user_id),
            embedding=embeddings_model,
        )

        # 3. Use Langchain's RetrievalQA to combine documents and generate recommendations
        llm = get_llm_client()
        system_prompt = get_recommendation_sys_prompt()

        # Ensure prompt template has the expected variables
        prompt_template = PromptTemplate(
            template=system_prompt,
            input_variables=["context", "query"]
        )

        # Create a RetrievalQA chain with proper configuration
        qa_chain = RetrievalQA.from_chain_type(
            llm=llm,
            chain_type="stuff",
            retriever=es_store.as_retriever(),
            chain_type_kwargs={
                "prompt": prompt_template,
                "document_variable_name": "context"  # This is important
            },
            return_source_documents=True,
        )

        # Run the query
        result = qa_chain.invoke({"query": query})
        logger.info("RAG query result: %s", result)

        # 4. Format the results into RecommendationResponse
        # Parse the JSON string from result["result"]
        llm_output = json.loads(result["result"])

        # Extract overall_summary and outfits from the parsed JSON
        #overall_summary = llm_output.get("overall_summary", "No summary available.")
        outfits_data = llm_output.get("outfits", [])

        # Create Outfit objects from outfits_data, limiting to a maximum of 3 outfits
        outfits = []
        for outfit_data in outfits_data[:3]:  # Limit to the first 3 outfits
            items = []
            for item_data in outfit_data.get("items", []):
                item = RecommendationItem(
                    item_type=item_data["item_type"],
                    image_url=item_data["image_url"],
                    style=item_data["style"],
                    color=item_data["color"],
                    pattern=item_data["pattern"],
                    material=item_data["material"]
                )
                items.append(item)

            outfit = Outfit(
                outfit_id=outfit_data["outfit_id"],
                recommendation_reason=outfit_data["recommendation_reason"],
                items=items
            )
            outfits.append(outfit)

        # Create the RecommendationResponse object
        recommendations = RecommendationResponse(
            type=ResponseType.recommendation,
            #overall_summary=overall_summary,
            outfits=outfits
        )

        return recommendations

    except Exception as e:
        logger.error("RAG recommendation failed: %s", e)
        raise
    
async def get_daily_lucky_color(user_uuid: str, date: datetime.date, db = Depends(get_mongo_db)) -> str | None:
    """
    Returns the lucky color for a specific day based on user's profile and Nine Star Astrology.
    """
    try:
        db = await db  # Resolve the dependency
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