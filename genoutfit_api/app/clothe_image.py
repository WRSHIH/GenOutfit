import os
import uuid
import tempfile
import base64
import json
import io
from PIL import Image
from rembg import remove
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from typing import List


from utilities.auth import get_current_user_uuid
from utilities.logger_config import logger
from utilities.config import settings
# from utilities.database import get_es_client # 假設您有此函數來獲取 ES 客戶端

# LangChain and Google Gemini imports
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from PIL import Image

router = APIRouter()

# 輔助函數：讀取分析提示
def get_clothe_parser_prompt():
    # 假設此腳本在 app/ 目錄下，提示在 static/ 目錄下
    prompt_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'clothe_parser_prompt.txt')
    try:
        with open(prompt_path, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        logger.error(f"Prompt file not found at {prompt_path}")
        raise HTTPException(status_code=500, detail="Internal server error: Missing analysis prompt.")

@router.post("/clothes", dependencies=[Depends(get_current_user_uuid)])
async def upload_clothe_images(
    user_uuid: str = Depends(get_current_user_uuid),
    files: List[UploadFile] = File(...)
) -> JSONResponse:
    print("User %s is uploading %d files", user_uuid, len(files))
    # 最多一次上傳6張圖
    if len(files) > 6:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Too many files. A maximum of 6 files are allowed per request."
        )

    # 檢查每個檔案是不是rembg支援的圖片格式
    supported_formats = ['image/png', 'image/jpeg', 'image/webp']
    for file in files: 
        if file.content_type not in supported_formats:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"Unsupported file format: {file.content_type}. Supported formats are: {', '.join(supported_formats)}."
            )   
    # 處理圖片並分析
    try:
        # Read all file contents first
        files_data = []
        for file in files:
            contents = await file.read()
            files_data.append({"filename": file.filename, "contents": contents})
            
        processed_files_info = parse_and_analyze_images(files_data, user_uuid)
    except Exception as e:
        logger.error("Error processing files for user %s: %s", user_uuid, e)
        raise HTTPException(status_code=500, detail="Failed to process files due to an internal error.")    

    return JSONResponse(
        content={
            "message": "File processing complete.",
            "results": processed_files_info
        },
        status_code=status.HTTP_201_CREATED
    )
    
def parse_and_analyze_images(files_data: List[dict], user_uuid: str)-> List[dict]:
    '''
    files_data: List of dicts with keys 'filename' and 'contents', contents must be base64.b64encode(image_bytes).decode('utf-8')
    user_uuid: The UUID of the user uploading the files
    Returns a list of dicts with analysis results for each file.
    '''
    
    # 初始化 Gemini 模型和讀取提示
    try:
        llm = ChatGoogleGenerativeAI(model=settings.GEMINI_MODEL, google_api_key=settings.GEMINI_API_KEY)
        analysis_prompt_template = get_clothe_parser_prompt()
        logger.info("analysis_prompt_template: %s", analysis_prompt_template)
    except Exception as e:
        logger.error("Failed to initialize Gemini model or load prompt: %s", e)
        raise HTTPException(status_code=500, detail="Failed to initialize analysis service.")

    # 初始化 Elasticsearch 客戶端
    # es = get_es_client()
    
    # 將 user_uuid 作為子目錄，路徑變為 uploads/clothes/{user_uuid}
    upload_dir = os.path.join(settings.OUTFIT_IMAGE_DIR, user_uuid)
    print("Upload directory:", upload_dir)
    os.makedirs(upload_dir, exist_ok=True)


    processed_files_info = []

    for file_data in files_data:
        filename = file_data["filename"]
        image_base64 = file_data["contents"]
        try:
            # # 為了避免檔名衝突，我們建立一個唯一的檔名
            # #去背的檔名為原主檔名的最後加上 _processed
            # file_extension = os.path.splitext(filename)[1]
            # unique_filename = f"{uuid.uuid4().hex}{file_extension}"
            # file_stem, file_ext = os.path.splitext(unique_filename)
            # processed_filename = f"{file_stem}_processed{file_ext}"
            # processed_file_path = os.path.join(upload_dir, processed_filename)
            
            
            # input_image = Image.open(io.BytesIO(contents)) # 從記憶體中的位元組建立 PIL Image 物件
            # logger.info("Starting remove background: %s", processed_file_path)
            # output_image = remove(input_image)  #使用 rembg 移除背景，輸出仍為 PIL Image 物件            
            # output_image.save(processed_file_path, format="PNG")
            # logger.info("Processed file saved as: %s", processed_file_path)
            
            # # 去背後的圖透過langchain使用gemini API作服裝分析
            # with open(processed_file_path, "rb") as image_file:
            #     image_base64 = base64.b64encode(image_file.read()).decode('utf-8')

            
            message = HumanMessage(
                content=[
                    {"type": "text", "text": analysis_prompt_template},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{image_base64}"},
                    },
                ]
            )
            
            logger.info("Sent image for analysis: %s", filename)          
            response = llm.invoke([message])
            analysis_content = response.content.strip().replace("```json", "").replace("```", "").strip()
            analysis_json = json.loads(analysis_content)
            logger.info("Analysis result for file %s: %s", filename, analysis_json)

            # 分析的結果用elasticsearch存起來
            doc_id = uuid.uuid4().hex
            document_to_index = {
                "metadata": {
                    "user_uuid": user_uuid,
                    "original_filename": filename,
                    "document_id": doc_id
                },
                "analysis": analysis_json
            }
            
            # es.index(index=user_uuid, id=doc_id, document=document_to_index)
            logger.info("user-%s Indexed document: %s  ", user_uuid, doc_id)
            logger.info(document_to_index)
            processed_files_info.append({
                "filename": filename,
                "document_id": doc_id,
                "status": "processed"
            })

        except json.JSONDecodeError as e:
            logger.error("Failed to parse JSON from Gemini for file %s. Error: %s. Content: %s", filename, e, analysis_content)
            processed_files_info.append({"filename": filename, "status": "failed", "error": "Analysis result was not valid JSON."})
        except Exception as e:
            logger.error("An error occurred while processing file %s: %s", filename, e)
            processed_files_info.append({"filename": filename, "status": "failed", "error": str(e)})
    
    return processed_files_info

if __name__ == "__main__":
    # test the parse_and_analyze_images function
    test_files = [
        {
            "filename": "test_image_1.jpg",
            "contents": open("../tests/data/clothe.jps", "rb").read()
        }]
    user_uuid = "test_user_uuid"
    results = parse_and_analyze_images(test_files, user_uuid)
    print("Test results:", results)
    # This is just for testing purposes, remove or comment out in production
    # You can run this script directly to test the function with a sample image.
    # Make sure to adjust the path to the test image accordingly.   
    