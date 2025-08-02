from fastapi import APIRouter, HTTPException, Depends, status, Form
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

# 這個 Pydantic 模型現在作為一個資料容器和驗證器，而不是直接的請求 Body
class UserCreate(BaseModel):
    username: Optional[str] = None
    email: EmailStr
    password: str = Field(..., min_length=6)
    birthday: Optional[date] = None
    gender: Optional[str] = None
    zodiac_sign_9: Optional[str] = None

# 建立一個相依性函式，它會從表單資料中收集資料並填充 Pydantic 模型。
# 這樣做可以保留 Pydantic 的所有驗證功能，同時讓 Swagger UI 顯示獨立欄位。
def get_user_from_form(
    email: EmailStr = Form(..., description="User's email address (required)."),
    password: str = Form(..., min_length=6, description="User's password (min 6 characters, required)."),
    username: Optional[str] = Form(None, description="User's display name (optional)."),
    birthday: Optional[date] = Form(None, description="User's birthday in YYYY-MM-DD format (optional)."),
    gender: Optional[str] = Form(None, description="User's gender (optional)."),
    zodiac_sign_9: Optional[str] = Form(None, description="User's zodiac sign (optional).")
) -> UserCreate:
    return UserCreate(
        email=email,
        password=password,
        username=username,
        birthday=birthday,
        gender=gender,
        zodiac_sign_9=zodiac_sign_9
    )

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    db: Database = Depends(get_mongo_db),
    # 將我們的相依性函式注入到路徑操作函式中，以接收表單資料
    user: UserCreate = Depends(get_user_from_form)
):
    users_collection = db.users
    
    if users_collection.find_one({"email": user.email}):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    hashed_password = pwd_context.hash(user.password)

    # 使用 UserInDB 模型作為 DAO 來建立使用者物件
    new_user_dao = UserInDB(
        **user.model_dump(exclude={"password"}),
        password=hashed_password
    )

    # 將 DAO 物件轉換為與 JSON 相容的字典後存入 MongoDB
    users_collection.insert_one(new_user_dao.model_dump(mode="json"))

    return {"message": "User registered successfully", "user_uuid": new_user_dao.uuid}