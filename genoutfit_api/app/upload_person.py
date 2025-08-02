from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from typing import Dict
import os
from PIL import Image
import io

router = APIRouter()

# 這裡只定義此端點自己的路徑，即 /person
@router.post("/person")
async def upload_person_image(file: UploadFile = File(...)) -> Dict[str, str]:
    if not file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="File type not supported. Please upload an image.")

    try:
        # Read the image file
        image_data = await file.read()
        image = Image.open(io.BytesIO(image_data))

        # Save the image to a designated directory
        save_path = os.path.join("uploads", file.filename)
        image.save(save_path)

        return JSONResponse(content={"message": "Image uploaded successfully", "file_path": save_path})

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An error occurred while uploading the image: {str(e)}")