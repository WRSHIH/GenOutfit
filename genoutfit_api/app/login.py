from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from passlib.context import CryptContext
from pymongo.database import Database

from ..utilities.database import get_mongo_db
from ..utilities.auth import create_access_token
from ..utilities.logger_config import logger # 修正 import 路徑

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
    email_for_login = form_data.username
    logger.info("Login attempt for user: %s", email_for_login)
    
    users_collection = db.users
    user = users_collection.find_one({"email": email_for_login})

    if not user or not pwd_context.verify(form_data.password, user["password"]):
        logger.warning("Login failed for user: %s. Incorrect email or password.", email_for_login)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token = create_access_token(data={"sub": user["uuid"]})
    
    logger.info("User %s logged in successfully.", email_for_login)
    return {"access_token": access_token, "token_type": "bearer"}