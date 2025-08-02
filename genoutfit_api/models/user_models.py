import uuid
from pydantic import BaseModel, Field, EmailStr
from typing import Optional
from datetime import date


# 這個模型代表儲存在 MongoDB 中的完整使用者文件結構
class UserInDB(BaseModel):
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: str
    email: EmailStr
    password: str  # 儲存的是雜湊後的密碼
    birthday: Optional[date] = None
    gender: Optional[str] = None
    zodiac_sign_9: Optional[str] = None

    class Config:
        # 允許 Pydantic 模型與非字典物件（如 ORM 模型）一起使用，雖然這裡不是必須，但是個好習慣
        orm_mode = True