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
        else:
            logger.warning("Location or date not provided in user query, skipping weather forecast.")
        
        lucky_color = None
        if user_query_keys.date:
            lucky_color =  get_daily_lucky_color(user_uuid, user_query_keys.date, db) # Pass the resolved db client
        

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
from langchain_core.documents import Document

def format_docs(docs: List[Document]) -> str:
    """
    Prepares the document context for the LLM by formatting each document
    to include its page content and metadata.
    """
    return "\n\n".join(
        f"Content: {doc.page_content}\nMetadata: {json.dumps(doc.metadata, ensure_ascii=False)}" for doc in docs
    )

# async def get_rag_recommendations_NG(user_id: UUID, query_keys: UserQueryAnalysisResult, weather_forecast: WeatherForecast | None, luck_color: str | None = None, es_client = Depends(get_es_client)) -> RecommendationResponse:
#     """
#     Retrieves outfit recommendations using RAG based on analysis and weather.
#     """
#     try:
#         # 1. Prepare the query
#         query = f"Find outfits suitable for: {query_keys.occasion}, {query_keys.overall_style}. "
#         if weather_forecast:
#             time_period_temperature = None
#             if query_keys.time_period and weather_forecast.forecast:
#                 for forecast in weather_forecast.forecast:
#                     if forecast.time_period == query_keys.time_period:
#                         time_period_temperature = forecast.temperature_range
#                         break
#             if time_period_temperature:
#                 query += f"Consider the weather: {weather_forecast.summary}, temperature: {time_period_temperature}. "
#             else:
#                 query += f"Consider the weather: {weather_forecast.summary}, temperature: {weather_forecast.forecast[0].temperature_range if weather_forecast.forecast else 'N/A'}. "
#         if luck_color:
#             query += f"Incorporate the lucky color: {luck_color}. "

#         # 2. Retrieve relevant documents from Elasticsearch
#         embeddings_model = GoogleGenerativeAIEmbeddings(
#             model=settings.GEMINI_EMBEDDING_MODEL,
#             google_api_key=settings.GEMINI_API_KEY)

#         es_store = ElasticsearchStore(
#             es_connection=es_client,
#             index_name=str(user_id),
#             embedding=embeddings_model,
#         )
#         retriever = es_store.as_retriever(search_kwargs={"k": 3})

#         # 3. Use Langchain Expression Language (LCEL) to build the RAG chain
#         llm = get_llm_client()
#         system_prompt = get_recommendation_sys_prompt()
#         prompt_template = ChatPromptTemplate.from_template(system_prompt)

#         # Define the RAG chain using the pipe operator
#         rag_chain = (
#             {
#                 "context": retriever | format_docs, 
#                 "query": RunnablePassthrough()
#             }
#             | prompt_template
#             | llm
#             | StrOutputParser()
#         )

#         # Run the query
#         result_json_str = await rag_chain.ainvoke(query)
#         logger.info("RAG query result: %s", result_json_str)

#         # 4. Format the results into RecommendationResponse
#         llm_output = json.loads(result_json_str)

#         overall_summary = llm_output.get("overall_summary", "No summary available.")
#         outfits_data = llm_output.get("outfits", [])

#         # Create Outfit objects from outfits_data
#         outfits = []
#         for outfit_data in outfits_data[:3]:
#             items = []
#             for item_data in outfit_data.get("items", []):
#                 item = RecommendationItem(
#                     item_type=item_data["item_type"],
#                     image_url=item_data["image_url"],
#                     style=item_data["style"],
#                     color=item_data["color"],
#                     pattern=item_data["pattern"],
#                     material=item_data["material"]
#                 )
#                 items.append(item)

#             outfit = Outfit(
#                 outfit_id=outfit_data["outfit_id"],
#                 recommendation_reason=outfit_data["recommendation_reason"],
#                 items=items
#             )
#             outfits.append(outfit)

#         # Create the RecommendationResponse object
#         recommendations = RecommendationResponse(
#             type=ResponseType.recommendation,
#             overall_summary=overall_summary,
#             outfits=outfits
#         )

#         return recommendations

#     except Exception as e:
#         logger.error("RAG recommendation failed: %s", e)
#         raise

async def get_rag_recommendations(user_id: UUID, query_keys: UserQueryAnalysisResult, weather_forecast: WeatherForecast | None, luck_color: str | None = None, es_client = Depends(get_es_client)) -> RecommendationResponse:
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
        retriever = es_store.as_retriever(search_kwargs={"k": 6})
        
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

        # Create a lookup map from outfit_id to the full document for easy and fast access
        docs_by_outfit_id = {
            doc.metadata['outfit_id']: doc 
            for doc in retrieved_docs if 'outfit_id' in doc.metadata
        }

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
            logger.error(f"Failed to parse LLM response as JSON: {e}. Response was: {result_json_str}")
            raise HTTPException(status_code=500, detail="Failed to process recommendation plan.")

        overall_summary = llm_plan.get("overall_summary", "No summary available.")
        outfits_plan = llm_plan.get("outfits", [])

        outfits = []
        for outfit_plan in outfits_plan:
            outfit_id = outfit_plan.get("outfit_id")
            doc = docs_by_outfit_id.get(outfit_id)

            if not doc:
                logger.warning(f"Outfit ID '{outfit_id}' from LLM not found in retrieved docs. Skipping.")
                continue

            # Build the RecommendationItem using the *actual* data from Elasticsearch metadata
            item = RecommendationItem(
                item_type=doc.metadata.get("item_type", "N/A"),
                image_url=doc.metadata.get("image_url", "N/A"), # This is now guaranteed to be correct
                style=doc.metadata.get("style", "N/A"),
                color=doc.metadata.get("color", []),
                pattern=doc.metadata.get("pattern", "N/A"),
                material=doc.metadata.get("material", [])
            )
            
            outfit = Outfit(
                outfit_id=outfit_id,
                recommendation_reason=outfit_plan.get("recommendation_reason", ""),
                items=[item] # Assuming one item per outfit_id
            )
            outfits.append(outfit)

        # Create the final RecommendationResponse object
        recommendations = RecommendationResponse(
            type=ResponseType.recommendation,
            overall_summary=overall_summary,
            outfits=outfits
        )

        return recommendations

    except Exception as e:
        logger.error(f"RAG recommendation failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="An error occurred during recommendation.")
    
async def get_daily_lucky_color(user_uuid: str, date: datetime.date, db) -> str | None:
    """
    Returns the lucky color for a specific day based on user's profile and Nine Star Astrology.
    """
    try:
        # The db object is already resolved, no need for 'await'
        users_collection = db.users
        user_profile = await users_collection.find_one({"uuid": user_uuid})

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