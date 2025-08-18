import asyncio
import json
import os
import datetime
import tempfile
import shutil
import requests
from fastapi import APIRouter, Depends, HTTPException, Form
from pydantic import BaseModel, Field
from typing import List, Dict, Optional
from uuid import UUID
from enum import Enum

from elasticsearch import Elasticsearch
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_elasticsearch import ElasticsearchStore  # Import from langchain-elasticsearch
from langchain_core.prompts import ChatPromptTemplate
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from langchain_core.documents import Document


from models.user_models import GenderEnum
from utilities.llm_client import get_llm_client
from utilities.weather_forecast import get_weather_forecast, WeatherForecast
from utilities import database
from utilities.logger_config import logger
from utilities.auth import get_current_user_uuid
from utilities.nine_star import NineStarAnalyzer
from utilities.config import settings
from utilities.database import get_mongo_db, get_es_client
from utilities.fitroom_helper import VirtualTryOn, TryOnInfo, ClothType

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
    try_on_task_id: Optional[str] = None  # Optional field for try-on task ID
    try_on_status_url: Optional[str] = None  # Optional field for try-on status URL
    try_on_tokeen: Optional[str] = None  # Optional field for try-on token/API key
    try_on_task_error_message: Optional[str] = None  # Optional field for try-on task error message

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
    date: Optional[datetime.date] = Field(default_factory=datetime.date.today)
    time_period: Optional[str] = None
    occasion: Optional[str] = None
    overall_style: Optional[str] = None

@router.post("/recommendation", response_model=RecommendationResponse,  dependencies=[Depends(get_current_user_uuid)])
async def recommend_outfits(user_uuid: str = Depends(get_current_user_uuid),
                            user_query: str = Form(..., description="User's query for outfit recommendation"),
                            need_try_on: bool = Form(True, description="Whether to include virtual try-on images in the response, it it's True, the response will include try-on images status URL and query tokenfor the recommended outfits."),
                            es_client: Elasticsearch = Depends(database.get_es_client),
                            db = Depends(get_mongo_db)): # Add the dependency here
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
            logger.info("Weather forecast for location %s on date %s: %s", user_query_keys.location, user_query_keys.date, weather_forecast.summary if weather_forecast else "No forecast available")
        else:
            logger.warning("Location or date not provided in user query, skipping weather forecast.")
        
        lucky_color = None
        if user_query_keys.date:
            lucky_color = await get_daily_lucky_color(user_uuid, user_query_keys.date, db) # Pass the resolved db client
            logger.info("Lucky color for user %s on %s: %s", user_uuid, user_query_keys.date, lucky_color)

        # 3. RAG with Elasticsearch to find suitable outfits
        recommendations = await get_rag_recommendations(user_uuid, user_query_keys, weather_forecast, lucky_color, es_client, need_try_on)

        return recommendations

    except Exception as e:
        logger.error("Recommendation failed: %s", e, exc_info=True)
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



def format_docs(docs: List[Document]) -> str:
    """
    Prepares the document context for the LLM by formatting each document
    to include its page content and metadata.
    """
    return "\n\n".join(
        f"Content: {doc.page_content}\nMetadata: {json.dumps(doc.metadata, ensure_ascii=False)}" for doc in docs
    )

def get_image_url(outfit_id: str, retrieved_docs: List[Document]) -> str:
    """
    Retrieves the image URL for a given outfit_id from the retrieved documents.
    If not found, returns a placeholder or "N/A".
    """
    for doc in retrieved_docs:
        if doc.metadata.get("outfit_id") == outfit_id:
            return doc.metadata.get("image_url", "N/A")
    logger.warning("Image URL not found for outfit_id: %s", outfit_id)
    return "N/A"

async def get_rag_recommendations(user_id: UUID, query_keys: UserQueryAnalysisResult, weather_forecast: WeatherForecast | None, luck_color: str | None = None, es_client = Depends(get_es_client), need_try_on: bool = True) -> RecommendationResponse:
    """
    Retrieves outfit recommendations using RAG based on analysis and weather.
    This function uses a two-step process:
    1. Retrieve documents from Elasticsearch and ask the LLM to create a "plan" 
       (selecting outfit_ids and providing reasons).
    2. Enrich the plan with actual data (like image_url) from the retrieved documents 
       to ensure data accuracy.
    """
    logger.info("Starting RAG recommendation process for user_id: %s", user_id)
    try:
        # 1. Prepare the query for retrieval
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
            elif weather_forecast.forecast:
                query += f"Consider the weather: {weather_forecast.summary}, temperature: {weather_forecast.forecast[0].temperature_range}. "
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
        # Retrieve more documents to give the LLM a better selection pool
        retriever = es_store.as_retriever(search_kwargs={"k": 24})
        
        # Manually retrieve documents to be used for both LLM context and later data enrichment
        retrieved_docs = await retriever.ainvoke(query)

        # --- START: Add this block to log the retrieved documents ---
        logger.debug(f"--- Retrieved {len(retrieved_docs)} documents from Elasticsearch for the query ---")
        for i, doc in enumerate(retrieved_docs):
            logger.debug("Document [%d]:", i+1)
            logger.debug("  - Page Content: %s", doc.page_content)
            logger.debug(f"  - Metadata: %s", doc.metadata)
        logger.debug("-----------------------------------------------------------------")
        # --- END: Add this block ---

        # 3. Use Langchain to get a recommendation plan from the LLM
        llm = get_llm_client()
        system_prompt = get_recommendation_sys_prompt()
        prompt_template = ChatPromptTemplate.from_template(system_prompt)

        # Format the context that will be sent to the LLM
        formatted_context = format_docs(retrieved_docs)
        logger.debug("--- Context being sent to LLM ---\n%s\n------------------------------------", formatted_context)

        rag_chain = (
            {
                "context": lambda x: formatted_context, # Use the pre-formatted context
                "query": RunnablePassthrough()
            }
            | prompt_template
            | llm
            | StrOutputParser()
        )

        # Run the query to get the plan from the LLM
        result_json_str = await rag_chain.ainvoke(query)
        logger.info("RAG query result (plan from LLM): %s", result_json_str)

        # 4. Parse the LLM's plan and build the final response using original data
        try:
            # Clean up potential markdown formatting from the LLM response
            if "```json" in result_json_str:
                clean_json_str = result_json_str.split("```json\n", 1)[1].rsplit("\n```", 1)[0]
            else:
                clean_json_str = result_json_str
            llm_plan = json.loads(clean_json_str)
        except (json.JSONDecodeError, IndexError) as e:
            logger.error("Failed to parse LLM response as JSON: %s. Response was: %s", e, result_json_str)
            raise HTTPException(status_code=500, detail="Failed to process recommendation plan.")


        #Add the missed outfit_id to the llm_plan 
        if "outfits" in llm_plan:  
            for outfit in llm_plan["outfits"]:
                if "outfit_id" not in outfit:
                    # Attempt to find the outfit_id in the retrieved documents
                    for doc in retrieved_docs:
                        if doc.metadata.get("outfit_id") == outfit.get("outfit_id"):
                            outfit["image_url"] = doc.metadata.get("image_url")
                            break
                    else:
                        logger.warning("Outfit ID not found in retrieved documents for outfit: %s", outfit)
        
        # Get user's profile to get person image
        # 輸出目錄為 <OUTFIT_IMAGE_DIR>/<user_uuid>/
        personal_image_url = os.path.join(settings.OUTFIT_IMAGE_DIR, user_id, "front_image.png") # TODO: need to get from user profile
        
        
        # Convert the data for data validation
        overall_summary = llm_plan.get("overall_summary", "No summary available.")
        outfits_plan = llm_plan.get("outfits", [])
        outfits = []
        for outfit_plan in outfits_plan:
            outfit_id = outfit_plan.get("outfit_id")
            items_for_outfit = []
            for item_plan in outfit_plan["items"]:
                item = RecommendationItem(
                    item_type = item_plan.get("item_type", "N/A"),
                    image_url = item_plan.get("image_url") if 'image_url' in item_plan else get_image_url(outfit_id, retrieved_docs),
                    style = item_plan.get("style", "N/A"),
                    color = item_plan.get("color", []),
                    pattern = item_plan.get("pattern", "N/A"),
                    material = item_plan.get("material", [])
                )
                items_for_outfit.append(item)
            
            outfit = Outfit(
               outfit_id = outfit_id,
               recommendation_reason = outfit_plan.get("recommendation_reason", ""),
               items = items_for_outfit
            )
            # 虛擬試衣服務
            if need_try_on:
                logger.info("Starting virtual try-on for outfit_id: %s", outfit_id)
                try_on_info = try_on_virtual_clothes(personal_image_url, items_for_outfit)    
                if try_on_info:
                    outfit.try_on_task_id = try_on_info.task_id
                    outfit.try_on_status_url = try_on_info.status_url
                    outfit.try_on_tokeen = try_on_info.token
                    outfit.try_on_task_error_message = try_on_info.error_message
                
            outfits.append(outfit)
            

        # Create the final RecommendationResponse object
        recommendations = RecommendationResponse(
            type = ResponseType.recommendation,
            overall_summary = overall_summary,
            outfits = outfits
        )

        return recommendations

    except Exception as e:
        logger.error("RAG recommendation failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="An error occurred during recommendation.")
    


def try_on_virtual_clothes(human_image_url: str, clothes_info: list) -> TryOnInfo | None:

#     """
#     將人物模型圖片和服裝圖片傳送到虛擬試衣服務，並返回增加生成的試衣圖片詢問Task status的url。
#     """
    
    upper_cloth_image_path = None
    lower_cloth_image_path = None
    cloth_type = ClothType.UPPER  # Default to upper cloth type
    
    
    for clothes in clothes_info:
        clothes_image_url = clothes.image_url
        if not clothes_image_url:
            logger.warning("Clothes image URL is missing for item: %s", clothes.item_type)
            return None  # give up if no image URL is provided
            
        if clothes.item_type in ["top"]:
            cloth_type = ClothType.UPPER
            upper_cloth_image_path = clothes_image_url
        elif clothes.item_type in ["bottom"]:
            if len(clothes_info) == 2:
                cloth_type = ClothType.COMBO
                lower_cloth_image_path = clothes_image_url
            else:
                cloth_type = ClothType.LOWER
        elif clothes.item_type in ["dress", "full_set"]:
            upper_cloth_image_path = clothes.image_url
            cloth_type = ClothType.FULL_SET
    
    try_on_service = VirtualTryOn(settings.TRY_ON_ACCESS_KEY)
    try_on_info = try_on_service.create_try_on_task(
        model_image_path=human_image_url,
        cloth_image_path=upper_cloth_image_path,
        cloth_type=cloth_type,
        lower_cloth_image_path=lower_cloth_image_path
    )
    if not try_on_info:
        logger.error("Failed to create try-on task for user image")
        return None
    logger.info("try-on result: %s", try_on_info.error_message)
    return try_on_info

    
    
# def try_on_virtual_clothes(human_image_url: str, clothes_info: list, category: Optional[str] = None) -> TryOnInfo | None:
#     """
#     將人物模型圖片和服裝圖片傳送到虛擬試衣服務，並返回增加生成的試衣圖片詢問Task status的url。
#     """
    
# #    return f"https://api-beijing.klingai.com/v1/images/kolors-virtual-try-on/fdsafdcv13r09fdsaf93erf" #for test

#     try_on_service = VirtualTryOn(access_key=settings.TRY_ON_ACCESS_KEY, secret_key=settings.TRY_ON_SECRET_KEY)
    
#     for index, clothes in enumerate(clothes_info):
#         clothes_image_url = clothes.image_url
#         if not clothes_image_url:
#             logger.warning("Clothes image URL is missing for item: %s", clothes.item_type)
#             return None  # Skip if no image URL is provided
        
#         # 處理虛擬試衣請求
#         if index == len(clothes_info) - 1: #last item
#             try_on_info = try_on_service.post_try_on_task(human_image_url, clothes_image_url, category)
#             if not try_on_info:
#                 logger.error("Failed to create try on task for item: %s", clothes.item_type)
#                 return None #give up if any item fails
#             return try_on_info
#         else:
#             try_on_info = try_on_service.execute(human_image_url, clothes_image_url, category)
#             #download the image from try_on_image_url of http
#             if not try_on_info:
#                 logger.error("Failed to create try on task for item: %s", clothes.item_type)
#                 return None #give up if any item fails
# #            if not try_on_info.image_url:
# #                logger.error("Try-on image URL is missing for item: %s", clothes.item_type)
# #                return try_on_info #give up if any item fails
#             # Download the image from try_on_image_url to a temporary file
#             try:
#                 response = requests.get(try_on_info.image_url, stream=True)
#                 response.raise_for_status()  # Raise HTTPError for bad responses (4xx or 5xx)
                
#                 temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
#                 with open(temp_file.name, 'wb') as out_file:
#                     shutil.copyfileobj(response.raw, out_file)
                
#                 # Set the temporary file path as the new human_image_url for the next iteration
#                 human_image_url = temp_file.name
#                 logger.info("Downloaded try-on image to temp file: %s", human_image_url)
#             except requests.exceptions.RequestException as e:
#                 logger.error("Failed to download try-on image: %s", e)
#                 try_on_info.error_message = f"Failed to download try-on image: {e}"
#                 return try_on_info #give up if any item fails
#             except Exception as e:
#                 logger.error("Failed to save try-on image to temp file: %s", e)
#                 try_on_info.error_message = f"Failed to save try-on image to temp file: {e}"
#                 return try_on_info #give up if any item fails
            
    
        
                
async def get_daily_lucky_color(user_uuid: str, date: datetime.date, db) -> str | None:
    """
    Returns the lucky color for a specific day based on user's profile and Nine Star Astrology.
    """
    try:
        # The db object is already resolved, no need for 'await'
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