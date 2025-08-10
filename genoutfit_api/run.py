import os
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

# 1. 在最上方匯入 logger 和 settings。
#    這會觸發 logger_config.py 的執行，它會接著匯入並使用已載入 .env 的 settings。
#    這是確保日誌被最先、最正確初始化的關鍵。
from utilities.logger_config import logger
from utilities.config import settings
from utilities.database import get_mongo_db  # 確保匯入 get_mongo_db

# 2. 匯入您集中的路由
from app.routes import router

# 使用 lifespan 事件來管理應用程式生命週期
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 應用程式啟動時執行的程式碼
    logger.info(f"Application startup complete. Log level: {settings.LOG_LEVEL}.")
    # 在應用程式啟動時建立 MongoDB 連線
    try:
        get_mongo_db()  # 呼叫 get_mongo_db 強制建立連線
        logger.info("MongoDB connection established during startup.")
    except Exception as e:
        logger.error(f"Failed to connect to MongoDB during startup: {e}")
        # 在這裡可以選擇中止應用程式啟動，或者繼續但記錄錯誤
        # raise e  # 如果您希望在連線失敗時中止啟動
    yield
    # 應用程式關閉時執行的程式碼
    logger.info("Application shutdown.")

# 建立 FastAPI 主實例
app = FastAPI(lifespan=lifespan)

# CORS middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 在生產環境中請調整此設定
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 掛載您集中的 API 路由，並加上 /api 前綴
app.include_router(router, prefix="/api")

@app.get("/", tags=["Root"])
def read_root():
    """一個簡單的根路徑，用來確認服務是否正常運作。"""
    logger.info("Root endpoint was hit.")
    return {"message": "Welcome to GenOutfit API"}

# 3. 修改 if __name__ == "__main__" 區塊
if __name__ == "__main__":
    # 移除 load_dotenv()，因為 Pydantic 的 Settings 已經自動處理了 .env 檔案。
    # 這可以避免重複載入，並讓設定來源更單一。

    
    # 建議：將 HOST 和 PORT 也交給 Pydantic Settings 管理，以集中化設定。
    # (您需要在 config.py 的 Settings 類別中加入 HOST 和 API_PORT)
    # host = settings.HOST 
    # port = settings.API_PORT
     

    # 如果您想維持現狀，使用 os.getenv 也可以：
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", 8080))
    
    
    # 啟動應用程式
    uvicorn.run(app, host=host, port=port)