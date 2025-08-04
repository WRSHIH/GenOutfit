from fastapi import APIRouter, Depends, status
from pymongo.database import Database
from datetime import datetime, UTC
from typing import Dict

# 將 from ..utilities... 改為絕對路徑
from utilities.auth import get_current_user_uuid
from utilities.database import get_mongo_db
from utilities.logger_config import logger

router = APIRouter()

@router.post("/logout", status_code=status.HTTP_200_OK, summary="User Logout")
def logout(
    db: Database = Depends(get_mongo_db), 
    user_uuid: str = Depends(get_current_user_uuid)
):
    """
    Logs out the current user by updating their logout_time.
    This endpoint requires a valid JWT token for authentication.
    """
    logger.info("User %s attempting to log out.", user_uuid)
    
    users_collection = db.users
    
    # 更新使用者的登出時間
    users_collection.update_one(
        {"uuid": user_uuid},
        {"$set": {"logout_time": datetime.now(UTC)}}
    )
    
    logger.info("User %s logged out successfully.", user_uuid)
    return {"message": "Logout successful"}