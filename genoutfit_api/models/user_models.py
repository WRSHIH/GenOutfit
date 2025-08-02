import uuid
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import Optional
from datetime import date, datetime, UTC  # 1. 引入 datetime 和 UTC
from enum import Enum


class GenderEnum(str, Enum):
    male = "male"
    female = "female"


# 這個模型代表儲存在 MongoDB 中的完整使用者文件結構
class UserInDB(BaseModel):
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: Optional[str] = None
    email: EmailStr
    password: str  # 儲存的是雜湊後的密碼
    birthday: Optional[date] = None
    gender: Optional[GenderEnum] = None
    zodiac_sign_9: Optional[int] = None
    created_time: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_time: datetime = Field(default_factory=lambda: datetime.now(UTC))
    
    # 增加登入和登出時間戳，預設為 None
    login_time: Optional[datetime] = None
    logout_time: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)