from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from passlib.context import CryptContext
from pymongo.database import Database
from datetime import datetime, UTC

from utilities.database import get_mongo_db
from utilities.auth import create_access_token, create_refresh_token
from utilities.logger_config import logger
from models.user_models import UserInDB

router = APIRouter()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

@router.post(
    "/login", 
    status_code=status.HTTP_200_OK,
    summary="User Login",
    description="""
Handles user login and returns a JWT access token.

**Important**: In the form below, please enter your **email address** in the `username` field.
"""
)
async def login(
    db: Database = Depends(get_mongo_db),
    form_data: OAuth2PasswordRequestForm = Depends()
):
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
    
    # 更新 login_time
    users_collection.update_one(
        {"uuid": user["uuid"]},
        {"$set": {"login_time": datetime.now(UTC)}}
    )

    user_uuid = user["uuid"]
    access_token = create_access_token(data={"sub": user_uuid})
    refresh_token = create_refresh_token(data={"sub": user_uuid})
    
    logger.info("User %s logged in successfully.", email_for_login)
    return {
        "access_token": access_token, 
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }