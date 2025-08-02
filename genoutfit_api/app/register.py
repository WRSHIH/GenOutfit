from fastapi import APIRouter, HTTPException, Depends, status, Form
from pydantic import BaseModel, Field, EmailStr
from passlib.context import CryptContext
from datetime import date
from pymongo.database import Database
from typing import Optional

# 修正後的 import 路徑
from ..utilities.database import get_mongo_db
from ..models.user_models import UserInDB, GenderEnum
from ..utilities.logger_config import logger # 修正 import 路徑

router = APIRouter()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# 這個 Pydantic 模型現在作為一個資料容器和驗證器
class UserCreate(BaseModel):
    username: Optional[str] = None
    email: EmailStr
    password: str = Field(..., min_length=6)
    birthday: Optional[date] = None
    # 2. 使用 Enum 作為類型，Pydantic 會自動驗證
    gender: Optional[GenderEnum] = None
    # 3. 將 zodiac_sign_9 改為整數，並使用 Field 加上驗證
    zodiac_sign_9: Optional[int] = Field(None, ge=1, le=9)

# 建立一個相依性函式，它會從表單資料中收集資料並填充 Pydantic 模型
def get_user_from_form(
    email: EmailStr = Form(..., description="User's email address (required)."),
    password: str = Form(..., min_length=6, description="User's password (min 6 characters, required)."),
    username: Optional[str] = Form(None, description="User's display name (optional)."),
    # 1. 接收原始的字串輸入，而不是直接轉換為 date
    birthday: Optional[str] = Form(None, description="User's birthday in YYYY-MM-DD format (optional)."),
    # 2. 接收原始的字串輸入
    gender: Optional[str] = Form(None, description="User's gender (optional)."),
    # 3. 接收原始的字串輸入
    zodiac_sign_9: Optional[str] = Form(None, description="User's zodiac sign (1-9, optional).")
) -> UserCreate:
    # 4. 手動處理空字串，將其轉換為 None
    #    只有在值不是空字串時，才將其傳遞給 Pydantic 模型
    user_data = {
        "email": email,
        "password": password,
        "username": username if username else None,
        "birthday": birthday if birthday else None,
        "gender": gender if gender else None,
        "zodiac_sign_9": zodiac_sign_9 if zodiac_sign_9 else None,
    }

    # 5. Pydantic 會在這裡進行最終的驗證
    #    因為空值已經被處理成 None，所以不會再有類型轉換的錯誤
    return UserCreate(**user_data)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    db: Database = Depends(get_mongo_db),
    user: UserCreate = Depends(get_user_from_form)
):
    logger.info("Registration attempt for email: %s", user.email)
    users_collection = db.users
    
    if users_collection.find_one({"email": user.email}):
        logger.warning("Registration failed: Email %s already exists.", user.email)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    hashed_password = pwd_context.hash(user.password)

    new_user_dao = UserInDB(
        **user.model_dump(exclude={"password"}),
        password=hashed_password
    )
    
    users_collection.insert_one(new_user_dao.model_dump(mode="json"))
    
    logger.info("User %s registered successfully with UUID: %s", user.email, new_user_dao.uuid)
    return {"message": "User registered successfully", "user_uuid": new_user_dao.uuid}