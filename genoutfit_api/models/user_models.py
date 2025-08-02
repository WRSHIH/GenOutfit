import uuid
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import Optional
from datetime import date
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
    # 3. 更新 gender 和 zodiac_sign_9 的類型以保持一致
    gender: Optional[GenderEnum] = None
    zodiac_sign_9: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)