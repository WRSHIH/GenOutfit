from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field # 1. 引入 Field
from typing import Optional
from datetime import date
from pymongo.database import Database

# 引入共用模組
from ..utilities.database import get_mongo_db
from ..utilities.auth import get_current_user_uuid
from ..models.user_models import GenderEnum 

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
    """
    Update the profile of the currently authenticated user.
    """
    users_collection = db.users

    # 6. 使用 .model_dump() 並排除未設定的欄位，Pydantic V2 的標準做法
    update_data = user_update.model_dump(exclude_unset=True)

    # 如果更新字典是空的，表示使用者沒有傳入任何要更新的欄位
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No update data provided"
        )

    # 在 MongoDB 中執行更新操作
    result = users_collection.update_one(
        {"uuid": user_uuid},
        {"$set": update_data}
    )

    # 如果找不到對應的 user (雖然在 token 驗證後不太可能發生)
    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    # 取得更新後的使用者文件並回傳
    updated_user = users_collection.find_one({"uuid": user_uuid})
    return updated_user