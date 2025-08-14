import uuid
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import Optional
from datetime import date, datetime, UTC
from enum import Enum


class GenderEnum(str, Enum):
    male = "male"
    female = "female"


# 解決 ImportError 的關鍵：加入這個模型
# 用於 API 接收註冊資料
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)
    username: Optional[str] = None
    birthday: Optional[date] = None
    gender: Optional[GenderEnum] = None
    zodiac_sign_9: Optional[int] = Field(None, ge=1, le=9)


# 用於 API 接收更新資料
class UserUpdate(BaseModel):
    username: Optional[str] = None
    birthday: Optional[date] = None
    gender: Optional[GenderEnum] = None
    zodiac_sign_9: Optional[int] = Field(None, ge=1, le=9)

# 新增：用於 API 接收密碼變更資料
class PasswordUpdate(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6)

# 用於 API 回傳公開的使用者資料
class UserProfile(BaseModel):
    uuid: str
    username: Optional[str] = None
    email: EmailStr
    birthday: Optional[date] = None
    gender: Optional[GenderEnum] = None
    zodiac_sign_9: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


# 這個模型代表儲存在 MongoDB 中的完整使用者文件結構
class UserInDB(BaseModel):
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: Optional[str] = None
    email: EmailStr
    password: str  # 儲存的是雜湊後的密碼
    birthday: Optional[date] = None
    gender: Optional[GenderEnum] = None
    zodiac_sign_9: Optional[int] = None
    front_image: Optional[str] = None

    created_time: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_time: datetime = Field(default_factory=lambda: datetime.now(UTC))
    login_time: Optional[datetime] = None
    logout_time: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)