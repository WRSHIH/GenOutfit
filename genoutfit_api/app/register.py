from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, Field, EmailStr
from passlib.context import CryptContext
from datetime import date
from pymongo.database import Database
from typing import Optional

# 修正後的 import 路徑
from ..utilities.database import get_mongo_db
from ..models import UserInDB # 引入我們的 DAO 模型

router = APIRouter()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str = Field(..., min_length=6)
    birthday: Optional[date] = None
    gender: Optional[str] = None
    zodiac_sign_9: Optional[str] = None

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(user: UserCreate, db: Database = Depends(get_mongo_db)):
    users_collection = db.users
    
    if users_collection.find_one({"email": user.email}):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    hashed_password = pwd_context.hash(user.password)

    # 使用 UserInDB 模型作為 DAO 來建立使用者物件
    # 將 UserCreate 的資料與雜湊後的密碼傳入
    new_user_dao = UserInDB(
        **user.model_dump(exclude={"password"}), # 使用 exclude 參數排除掉原始密碼
        password=hashed_password           # 傳入雜湊後的密碼
    )

    # 將 DAO 物件轉換為與 JSON 相容的字典 (會將 date 轉為字串)
    # 然後再存入 MongoDB
    users_collection.insert_one(new_user_dao.model_dump(mode="json"))

    return {"message": "User registered successfully", "user_uuid": new_user_dao.uuid}