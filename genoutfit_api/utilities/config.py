# Configuration settings for the GenOutfit API

import os
from dotenv import load_dotenv

# 這會從專案根目錄的 .env 檔案載入環境變數
load_dotenv()

class Settings:
    # JWT Settings
    SECRET_KEY: str = os.getenv("SECRET_KEY", "a_very_secret_key")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Database Settings
    MONGO_USER: str = os.getenv("MONGO_INITDB_ROOT_USERNAME")
    MONGO_PASSWORD: str = os.getenv("MONGO_INITDB_ROOT_PASSWORD")
    # 預設為 'localhost'，可以被 .env 中的 MONGO_HOST 覆寫
    MONGO_HOST: str = os.getenv("MONGO_HOST", "localhost") 
    MONGO_PORT: int = int(os.getenv("MONGO_PORT", 27017))
    
    # 使用讀取到的變數來建立 MongoDB 連線字串
    # ?authSource=admin 是必要的，因為我們是用 root 使用者進行認證
    MONGO_DETAILS: str = f"mongodb://{MONGO_USER}:{MONGO_PASSWORD}@{MONGO_HOST}:{MONGO_PORT}/?authSource=admin"

settings = Settings()