from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import date, datetime, UTC # 1. 引入 datetime 和 UTC
from pymongo.database import Database

# 引入共用模組
from ..utilities.database import get_mongo_db
from ..utilities.auth import get_current_user_uuid
from ..models.user_models import GenderEnum
from ..utilities.logger_config import logger

router = APIRouter()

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