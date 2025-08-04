from pymongo import MongoClient
from pymongo.database import Database
from .config import settings

# 1. 將 client 初始化為 None，避免在 import 時連線
client: MongoClient | None = None

def get_mongo_db() -> Database:
    """
    FastAPI Dependency.
    提供一個 MongoDB 資料庫實例。
    如果 client 不存在，則建立一個新的連線。
    """
    global client
    # 2. 只有在 client 不存在時才建立連線
    if client is None:
        client = MongoClient(str(settings.MONGO_DETAILS))
    
    # 3. 回傳資料庫物件
    return client.genoutfit