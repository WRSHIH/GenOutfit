from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from passlib.context import CryptContext
from pymongo.database import Database

from ..utilities.database import get_mongo_db
from ..utilities.auth import create_access_token

router = APIRouter()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# 透過 description 參數，在 Swagger UI 中加入清晰的說明
@router.post(
    "/login", 
    status_code=status.HTTP_200_OK,
    summary="User Login",
    description="""
Handles user login and returns a JWT access token.

**Important**: In the form below, please enter your **email address** in the `username` field.
"""
)
def login(db: Database = Depends(get_mongo_db), form_data: OAuth2PasswordRequestForm = Depends()):
    users_collection = db.users
    
    # OAuth2PasswordRequestForm 要求登入識別碼在 'username' 欄位中。
    # 我們的系統使用 email 登入，因此將其值賦予一個更清晰的變數名稱。
    email_for_login = form_data.username

    # 在 MongoDB 中透過 email 尋找使用者
    user = users_collection.find_one({"email": email_for_login})

    if not user or not pwd_context.verify(form_data.password, user["password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 產生 JWT token，將 user's uuid 存入 token
    access_token = create_access_token(
        data={"sub": user["uuid"]}
    )

    return {"access_token": access_token, "token_type": "bearer"}