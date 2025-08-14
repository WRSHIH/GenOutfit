from pymongo import MongoClient
from .config import settings

class MongoDB:
    def __init__(self):
        self.client = MongoClient(settings.MONGO_DETAILS)
        self.db = self.client.genoutfit # 你可以指定你的資料庫名稱

    def get_db(self):
        return self.db

mongodb = MongoDB()

# Dependency to get the database instance
def get_mongo_db():
    return mongodb.get_db()