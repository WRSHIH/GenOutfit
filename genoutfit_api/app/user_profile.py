from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.database import Database
from typing import Dict, Optional
from datetime import date
# 新增：從 pydantic 匯入 BaseModel, EmailStr, Field
from pydantic import BaseModel, EmailStr, Field

# 將 from ..utilities... 和 from ..models... 改為絕對路徑
from utilities.database import get_mongo_db
from utilities.auth import get_current_user_uuid
from utilities.logger_config import logger
# 修正：直接在這裡定義模型，或者從 models.user_models 匯入
from models.user_models import UserProfileUpdate, UserProfileResponse, GenderEnum


router = APIRouter()

@router.get(
    "/profile",
    response_model=UserProfileResponse,
    summary="Get User Profile"
)
def get_user_profile(
    db: Database = Depends(get_mongo_db),
    user_uuid: str = Depends(get_current_user_uuid)
):
    logger.info("User %s requested profile information.", user_uuid)
    users_collection = db.users

    user_profile = users_collection.find_one({"uuid": user_uuid})

    if not user_profile:
        logger.warning("Profile not found for user UUID: %s", user_uuid)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found"
        )

    logger.info("User %s retrieved profile information.", user_uuid)
    return user_profile

# Pydantic 模型：定義使用者可以更新的欄位 (全部設為可選)
class UserUpdate(BaseModel):
    username: Optional[str] = None
    birthday: Optional[date] = None
    gender: Optional[GenderEnum] = None
    zodiac_sign_9: Optional[int] = Field(None, ge=1, le=9, description="Zodiac sign must be a number between 1 and 9.")

# Pydantic 模型：定義回傳給前端的使用者資料格式 (不含密碼)
class UserProfile(BaseModel):
    uuid: str
    username: Optional[str] = None # username 可能尚未設定
    email: EmailStr
    birthday: Optional[date] = None
    gender: Optional[str] = None
    zodiac_sign_9: Optional[int] = None 

@router.patch("/profile", response_model=UserProfile, status_code=status.HTTP_200_OK)
def update_user_profile(
    user_update: UserUpdate,
    db: Database = Depends(get_mongo_db),
    user_uuid: str = Depends(get_current_user_uuid)
):
    logger.info("User %s attempting to update profile.", user_uuid)
    users_collection = db.users

    update_data = user_update.model_dump(exclude_unset=True)

    if not update_data:
        logger.warning("User %s provided no data to update.", user_uuid)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No update data provided"
        )

    # 2. 在更新資料中，手動加入目前的 UTC 時間到 updated_time 欄位
    update_data["updated_time"] = datetime.now(UTC)

    result = users_collection.update_one(
        {"uuid": user_uuid},
        {"$set": update_data}
    )

    if result.matched_count == 0:
        # 雖然不太可能發生，但還是加上日誌
        logger.error("Attempted to update profile for non-existent user UUID: %s", user_uuid)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    updated_user = users_collection.find_one({"uuid": user_uuid})
    logger.info("User %s successfully updated profile with data: %s", user_uuid, list(update_data.keys()))
    return updated_user