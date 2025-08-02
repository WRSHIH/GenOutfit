import uuid
from pydantic import BaseModel, Field, EmailStr, ConfigDict # 1. 引入 ConfigDict
from typing import Optional
from datetime import date


# 這個模型代表儲存在 MongoDB 中的完整使用者文件結構
class UserInDB(BaseModel):
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: Optional[str] = None
    email: EmailStr
    password: str  # 儲存的是雜湊後的密碼
    birthday: Optional[date] = None
    gender: Optional[str] = None
    zodiac_sign_9: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)