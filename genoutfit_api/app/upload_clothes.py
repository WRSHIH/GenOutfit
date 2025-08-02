from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.responses import JSONResponse
from typing import Dict
import os
import uuid
from ..utilities.auth import get_current_user_uuid # 引入剛剛建立的驗證函式

router = APIRouter()

# 這裡只定義此端點自己的路徑，即 /clothes
@router.post("/clothes")
async def upload_clothes_image(
    user_uuid: str = Depends(get_current_user_uuid), # 透過 Depends 取得 UUID
    file: UploadFile = File(...)
) -> Dict[str, str]:
    if not file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="File type not supported. Please upload an image.")

    upload_dir = "uploads/clothes"
    os.makedirs(upload_dir, exist_ok=True)

    # 使用 UUID 和原始副檔名來命名檔案
    file_extension = os.path.splitext(file.filename)[1]
    new_filename = f"{user_uuid}{file_extension}"
    file_path = os.path.join(upload_dir, new_filename)

    with open(file_path, "wb") as f:
        f.write(await file.read())

    return JSONResponse(content={"message": "File uploaded successfully", "file_path": file_path})