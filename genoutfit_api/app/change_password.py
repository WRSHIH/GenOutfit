from fastapi import APIRouter, Depends, HTTPException, status
from passlib.context import CryptContext
from pymongo.database import Database
from typing import Dict

# 將 from ..utilities... 和 from ..models... 改為絕對路徑
from utilities.database import get_mongo_db
from utilities.auth import get_current_user_uuid
from utilities.logger_config import logger
from models.user_models import ChangePasswordRequest

router = APIRouter()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

@router.post("/password", status_code=status.HTTP_200_OK, summary="Change User Password")
def change_user_password(
    # 統一使用 ChangePasswordRequest 模型
    password_update: ChangePasswordRequest,
    db: Database = Depends(get_mongo_db),
    user_uuid: str = Depends(get_current_user_uuid)
):
    """
    Allows an authenticated user to change their password.
    The user must provide their current password for verification.
    """
    logger.info("User %s attempting to change password.", user_uuid)
    users_collection = db.users
    
    # 1. 找到目前使用者
    user = users_collection.find_one({"uuid": user_uuid})
    if not user:
        # 雖然 get_current_user_uuid 已經驗證過，但多一層保護總是好的
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # 2. 驗證目前的密碼是否正確
    if not pwd_context.verify(password_update.current_password, user["password"]):
        logger.warning("User %s failed to change password due to incorrect current password.", user_uuid)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect current password")

    # 3. 將新密碼雜湊化
    hashed_new_password = pwd_context.hash(password_update.new_password)

    # 4. 更新資料庫中的密碼
    users_collection.update_one(
        {"uuid": user_uuid},
        {"$set": {"password": hashed_new_password}}
    )

    logger.info("User %s successfully changed their password.", user_uuid)
    return {"message": "Password updated successfully"}