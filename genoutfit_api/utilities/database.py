from pymongo import MongoClient
from pymongo.database import Database
from elasticsearch import Elasticsearch
from .config import settings
from .logger_config import logger

# MongoDB Client
# 1. 將 client 初始化為 None，避免在 import 時連線
mongo_client: MongoClient | None = None

def get_mongo_db() -> Database:
    """
    FastAPI Dependency.
    提供一個 MongoDB 資料庫實例。
    如果 mongo_client 不存在，則建立一個新的連線。
    """
    global mongo_client
    # 2. 只有在 client 不存在時才建立連線
    if mongo_client is None:
        mongo_client = MongoClient(str(settings.MONGO_DETAILS))
    
    # 3. 回傳資料庫物件
    return mongo_client.genoutfit


# Elasticsearch Client
# 建立一個單例的 Elasticsearch 客戶端
es_client: Elasticsearch | None = None

def get_es_client():
    """
    獲取 Elasticsearch 客戶端的單例。
    """
    global es_client
    if es_client is None:
        try:
            es_client = Elasticsearch(
                [settings.ELASTICSEARCH_URL],
                # 如果您的 Elasticsearch 需要認證，請在此處添加
                # basic_auth=("user", "password")
            )
            if not es_client.ping():
                raise ConnectionError(f"Could not connect to Elasticsearch for {settings.ELASTICSEARCH_URL}" )
            logger.info("Elasticsearch client initialized successfully.")
        except Exception as e:
            logger.error("Failed to initialize Elasticsearch client: %s", e)
            es_client = None # Reset on failure
            raise
    return es_client