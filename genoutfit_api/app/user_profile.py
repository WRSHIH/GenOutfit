from fastapi import APIRouter, Depends, HTTPException, status, Form
from pymongo.database import Database
from typing import Dict, Optional
from datetime import date, datetime, timezone

# 新增：從 pydantic 匯入 BaseModel, EmailStr, Field
from pydantic import BaseModel, EmailStr, Field

# 將 from ..utilities... 和 from ..models... 改為絕對路徑
from utilities.database import get_mongo_db
from utilities.auth import get_current_user_uuid
from utilities.logger_config import logger
# 修正：直接在這裡定義模型，或者從 models.user_models 匯入
from models.user_models import GenderEnum

        
router = APIRouter()

UTC = timezone.utc


class UserProfileResponse(BaseModel):
    """The user profile data returned by the API."""
    uuid: str = Field(description="The unique identifier for the user.")
    username: Optional[str] = Field(None, description="User's display name.")
    email: EmailStr = Field(description="User's email address.")
    birthday: Optional[date] = Field(None, description="User's birthday in YYYY-MM-DD format.")
    gender: Optional[GenderEnum] = Field(None, description="User's gender.")
    zodiac_sign_9: Optional[int] = Field(None, ge=1, le=9, description="Zodiac sign must be a number between 1 and 9.")

@router.get("/profile", 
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
    return UserProfileResponse(**user_profile)

# Pydantic 模型：定義使用者可以更新的欄位 (全部設為可選)

class UserProfileUpdate(BaseModel):
    """Fields that can be updated in the user's profile."""
    username: Optional[str] = Field(None, description="User's display name.")
    birthday: Optional[date] = Field(None, description="User's birthday in YYYY-MM-DD format.")
    gender: Optional[GenderEnum] = Field(None, description="User's gender.")
    zodiac_sign_9: Optional[int] = Field(None, ge=1, le=9, description="User's zodiac sign (1-9, optional).", json_schema_extra={"nullable": False})

# 建立一個相依性函式，它會從表單資料中收集資料並填充 Pydantic 模型
def get_user_from_form(
    username: Optional[str] = Form(None, description="User's display name (optional)."),
    birthday: Optional[date] = Form(None, description="User's birthday in YYYY-MM-DD format (optional)."),
    gender: Optional[GenderEnum] = Form(None,description="User's gender (optional)."),
    zodiac_sign_9: Optional[int] = Form(None, ge=1, le=9, description="User's zodiac sign (1-9, optional).** Don't send empty value **")
) -> UserProfileUpdate:
    # 現在 Pydantic 模型主要負責將資料打包
    return UserProfileUpdate(
        username=username,
        birthday=birthday,
        gender=gender,
        zodiac_sign_9=zodiac_sign_9
    )

@router.patch("/profile",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Update User Profile")
def update_user_profile(
    user_update: UserProfileUpdate = Depends(get_user_from_form),
    db: Database = Depends(get_mongo_db),
    user_uuid: str = Depends(get_current_user_uuid)
):
    logger.info("User %s attempting to update profile.", user_uuid)
    users_collection = db.users

    update_data = user_update.model_dump(exclude_unset=True)

    # 過濾掉 None 與 "" 值
    update_data = {k: v for k, v in update_data.items() if (v is not None and v != "")}
    

    # 將 birthday 轉換為字串
    if "birthday" in update_data:
        update_data["birthday"] = update_data["birthday"].isoformat()

    if not update_data:
        logger.warning("User %s provided no data to update.", user_uuid)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No update data provided"
        )

    # 在更新資料中，手動加入目前的 UTC 時間到 updated_time 欄位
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

    updated_user = UserProfileResponse(**users_collection.find_one({"uuid": user_uuid}))
    logger.info("User %s successfully updated profile with data: %s", user_uuid, list(update_data.keys()))
    return updated_user