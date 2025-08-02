from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from passlib.context import CryptContext
from pymongo.database import Database

from ..utilities.database import get_mongo_db
from ..utilities.auth import create_access_token # 假設 auth.py 中有此函式

router = APIRouter()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

@router.post("/login", status_code=status.HTTP_200_OK)
def login(db: Database = Depends(get_mongo_db), form_data: OAuth2PasswordRequestForm = Depends()):
    users_collection = db.users
    
    # 在 MongoDB 中尋找使用者
    user = users_collection.find_one({"email": form_data.username}) # OAuth2 form 使用 username 欄位來傳遞 email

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