from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict
import random

router = APIRouter()

class RecommendationRequest(BaseModel):
    occasion: str
    weather: str
    user_preferences: Dict[str, str]

class OutfitRecommendation(BaseModel):
    outfit_id: str
    description: str
    image_url: str

@router.post("/recommendations", response_model=List[OutfitRecommendation])
async def get_recommendations(request: RecommendationRequest):
    # Mock data for demonstration purposes
    mock_outfits = [
        {"outfit_id": "1", "description": "Casual summer outfit", "image_url": "http://example.com/outfit1.jpg"},
        {"outfit_id": "2", "description": "Formal winter attire", "image_url": "http://example.com/outfit2.jpg"},
        {"outfit_id": "3", "description": "Sporty look for outdoor activities", "image_url": "http://example.com/outfit3.jpg"},
    ]
    
    # Here you would implement the logic to filter outfits based on the request
    # For now, we return a random selection of outfits
    selected_outfits = random.sample(mock_outfits, k=min(3, len(mock_outfits)))
    
    return selected_outfits