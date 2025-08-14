# Configuration settings for the GenOutfit API

import os
from dotenv import load_dotenv
import datetime # 1. 引入 datetime


# 檢查環境變數是否已經設定
if not os.getenv("DOCKER_ENVIRONMENT"):
    load_dotenv(".env_run_api")
   

class Settings:
    # JWT Settings
    SECRET_KEY: str = os.getenv("SECRET_KEY", "a_very_secret_key")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 60))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", 90)) # 新增 Refresh Token 的效期

    # Database Settings
    MONGO_USER: str = os.getenv("MONGO_INITDB_ROOT_USERNAME")
    MONGO_PASS: str = os.getenv("MONGO_INITDB_ROOT_PASSWORD")
    MONGO_HOST: str = os.getenv("MONGO_HOST", "mongodb") # 預設連線到 Docker Compose 中的 Elasticsearch 服務
    MONGO_PORT: int = int(os.getenv("MONGO_PORT", 27017))
    MONGO_DB_NAME: str = os.getenv("MONGO_DB_NAME", "genoutfit_db")
    
    ELASTICSEARCH_URL: str = os.getenv("ELASTICSEARCH_URL", "http://elasticsearch:9200")  # 預設連線到 Docker Compose 中的 Elasticsearch 服務

    # AI API Settings
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "your_default_gemini_api_key")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")  # 預設使用 Gemini 2.5 Pro 模型
    GEMINI_EMBEDDING_MODEL: str = os.getenv("GEMINI_EMBEDDING_MODEL", "models/text-embedding-004")  # 預設使用 Gemini 的嵌入模型
    #GEMINI_EMBEDDING_MODEL: str = os.getenv("GEMINI_EMBEDDING_MODEL", "models/gemini-embedding-001")  # 預設使用 Gemini 的嵌入模型
    
    # 使用讀取到的變數來建立 MongoDB 連線字串
    # ?authSource=admin 是必要的，因為我們是用 root 使用者進行認證
    MONGO_DETAILS: str = f"mongodb://{MONGO_USER}:{MONGO_PASS}@{MONGO_HOST}:{MONGO_PORT}/?authSource=admin"

    # 加入日誌相關設定
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO').upper()
    LOG_TO_CONSOLE: bool = os.getenv('LOG_TO_CONSOLE', 'True') == 'True'
    LOG_FILE_MAX_BYTES: int = int(os.getenv('LOG_FILE_MAX_BYTES', 10485760)) # 10MB
    LOG_FILE_BACKUP_COUNT: int = int(os.getenv('LOG_FILE_BACKUP_COUNT', 7))
    LOG_FILE_DIR: str = os.getenv('LOG_FILE_DIR', 'logs') #不可改不開放，否則make run-api會permission denied
    LOG_FILE_NAME: str = os.getenv('LOG_FILE_NAME', f"app_{datetime.date.today().strftime('%Y%m%d')}.log")

    # 新增：圖片儲存路徑
    OUTFIT_IMAGE_DIR: str = os.getenv('OUTFIT_IMAGE_DIR', "uploads/outfits") #不可改不開放，否則make run-api會permission denied

    # Try-On Service Settings
    TRY_ON_ACCESS_KEY: str = os.getenv("TRY_ON_ACCESS_KEY", "your_default_try_on_access_key")
    TRY_ON_SECRET_KEY: str = os.getenv("TRY_ON_SECRET_KEY", "your_default_try_on_secret_key")

settings = Settings()