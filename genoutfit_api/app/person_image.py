from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, status
from fastapi.responses import JSONResponse
from typing import Dict
import os
from rembg import remove # 1. 引入 rembg
from pymongo.database import Database

from ..utilities.auth import get_current_user_uuid
from ..utilities.config import settings # 2. 引入設定
from ..utilities.database import get_mongo_db # 3. 引入資料庫相依性
from ..utilities.logger_config import logger

router = APIRouter()

# 步驟 1: 建立一個相依性函式來驗證圖片格式
async def valid_image_file(file: UploadFile = File(...)) -> UploadFile:
    """
    Dependency to validate that the uploaded file is a supported image type.
    """
    supported_content_types = ["image/jpeg", "image/png", "image/bmp"]
    if file.content_type not in supported_content_types:
        logger.warning("Upload failed: Unsupported file type '%s'.", file.content_type)
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type. Please upload a JPEG, PNG, or BMP image."
        )
    return file

# 這裡只定義此端點自己的路徑，即 /person
@router.post("/person", status_code=status.HTTP_200_OK)
async def upload_person_image(
    user_uuid: str = Depends(get_current_user_uuid),
    # 在 Depends() 階段就判別檔案格式
    file: UploadFile = Depends(valid_image_file),
    db: Database = Depends(get_mongo_db)
) -> Dict[str, str]:
    """
    Uploads a person's image, removes the background, saves it,
    and updates the user's document in the database.
    """
    logger.info("User %s is uploading a person image.", user_uuid)
    
    try:
        # 步驟 2: 讀取上傳檔案並使用 rembg 去背
        input_data = await file.read()
        logger.debug("Read %d bytes from uploaded file for user %s.", len(input_data), user_uuid)
        
        output_data = remove(input_data)
        logger.debug("Background removal completed for user %s.", user_uuid)

        # 步驟 3: 準備儲存路徑並存檔
        # rembg 輸出的檔案是 PNG 格式
        output_filename = "front_image.png"
        # 輸出目錄為 <OUTFIT_IMAGE_DIR>/<user_uuid>/
        user_image_dir = os.path.join(settings.OUTFIT_IMAGE_DIR, user_uuid)
        os.makedirs(user_image_dir, exist_ok=True)
        
        output_file_path = os.path.join(user_image_dir, output_filename)

        with open(output_file_path, "wb") as f:
            f.write(output_data)
        logger.info("Saved background-removed image for user %s to %s.", user_uuid, output_file_path)

        # 步驟 4: 更新 MongoDB 中的使用者文件
        users_collection = db.users
        users_collection.update_one(
            {"uuid": user_uuid},
            {"$set": {"front_image": output_file_path}}
        )
        logger.info("Updated front_image path in database for user %s.", user_uuid)

        return {"message": "File processed and uploaded successfully", "file_path": output_file_path}

    except Exception as e:
        logger.error("An error occurred during person image processing for user %s: %s", user_uuid, e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred during file processing."
        )