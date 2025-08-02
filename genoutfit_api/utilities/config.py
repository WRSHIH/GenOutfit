# Configuration settings for the GenOutfit API

import os
from dotenv import load_dotenv
import datetime # 1. 引入 datetime

# 這會從專案根目錄的 .env 檔案載入環境變數
load_dotenv()

class Settings:
    # JWT Settings
    SECRET_KEY: str = os.getenv("SECRET_KEY", "a_very_secret_key")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", 90)) # 新增 Refresh Token 的效期

    # Database Settings
    MONGO_USER: str = os.getenv("MONGO_INITDB_ROOT_USERNAME")
    MONGO_PASS: str = os.getenv("MONGO_INITDB_ROOT_PASSWORD")
    MONGO_HOST: str = os.getenv("MONGO_HOST", "mongodb")
    MONGO_PORT: int = int(os.getenv("MONGO_PORT", 27017))
    MONGO_DB_NAME: str = os.getenv("MONGO_DB_NAME", "genoutfit_db")

    # 使用讀取到的變數來建立 MongoDB 連線字串
    # ?authSource=admin 是必要的，因為我們是用 root 使用者進行認證
    MONGO_DETAILS: str = f"mongodb://{MONGO_USER}:{MONGO_PASS}@{MONGO_HOST}:{MONGO_PORT}/?authSource=admin"

    # 2. 加入日誌相關設定
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO').upper()
    LOG_TO_CONSOLE: bool = os.getenv('LOG_TO_CONSOLE', 'True') == 'True'
    LOG_FILE_MAX_BYTES: int = int(os.getenv('LOG_FILE_MAX_BYTES', 10485760)) # 10MB
    LOG_FILE_BACKUP_COUNT: int = int(os.getenv('LOG_FILE_BACKUP_COUNT', 7))
    LOG_FILE_DIR: str = os.getenv('LOG_FILE_DIR', 'logs')
    LOG_FILE_NAME: str = os.getenv('LOG_FILE_NAME', f"app_{datetime.date.today().strftime('%Y%m%d')}.log")

    # 新增：圖片儲存路徑
    OUTFIT_IMAGE_DIR: str = os.getenv("OUTFIT_IMAGE_DIR", "uploads/outfits")

settings = Settings()