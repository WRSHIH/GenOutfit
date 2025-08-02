import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI

# 引入我們要測試的 router 和相關的 dependency
from genoutfit_api.app.register import router as register_router
from genoutfit_api.utilities.database import get_mongo_db

# --- 模擬資料庫 ---

# 使用一個簡單的 list 來模擬記憶體中的資料庫集合
fake_users_db_collection = []

# 模擬 Pymongo 的 Collection 物件
class MockMongoCollection:
    def find_one(self, query):
        email_to_find = query.get("email")
        for user in fake_users_db_collection:
            if user.get("email") == email_to_find:
                return user
        return None

    def insert_one(self, document):
        fake_users_db_collection.append(document)

# 模擬 Pymongo 的 Database 物件
class MockDatabase:
    @property
    def users(self):
        return MockMongoCollection()

# 建立一個假的 get_mongo_db 函式來覆寫原始的相依性
async def override_get_mongo_db():
    return MockDatabase()

# --- 測試設定 ---

app = FastAPI()
app.include_router(register_router)
app.dependency_overrides[get_mongo_db] = override_get_mongo_db
client = TestClient(app)

# 使用 pytest fixture，在每個測試前清空假資料庫
@pytest.fixture(autouse=True)
def clear_fake_db():
    fake_users_db_collection.clear()
    yield
    fake_users_db_collection.clear()

# --- 測試案例 ---

def test_register_user_successfully():
    """
    測試情境：提供所有有效的選填欄位，應能成功註冊
    """
    # 準備 (Arrange)
    user_data = {
        "email": "test@example.com",
        "password": "a_strong_password",
        "username": "testuser",
        "birthday": "1990-01-01",
        "gender": "male", # 有效的 gender
        "zodiac_sign_9": 5  # 有效的 zodiac_sign_9
    }

    # 執行 (Act)
    response = client.post("/register", data=user_data)

    # 斷言 (Assert)
    assert response.status_code == 201
    response_data = response.json()
    assert response_data["message"] == "User registered successfully"
    assert "user_uuid" in response_data
    assert len(fake_users_db_collection) == 1
    assert fake_users_db_collection[0]["email"] == "test@example.com"
    assert fake_users_db_collection[0]["gender"] == "male"
    assert fake_users_db_collection[0]["zodiac_sign_9"] == 5

def test_register_with_existing_email_fails():
    """
    測試情境：使用已存在的 email 註冊，應會失敗
    """
    # 準備 (Arrange)：先在假資料庫中放入一個使用者
    fake_users_db_collection.append({"email": "existing@example.com", "password": "hashed_password"})
    new_user_data = {"email": "existing@example.com", "password": "another_password"}

    # 執行 (Act)
    response = client.post("/register", data=new_user_data)

    # 斷言 (Assert)
    assert response.status_code == 400
    assert response.json() == {"detail": "Email already registered"}

def test_register_with_invalid_gender_fails():
    """
    測試情境：提供無效的 gender，應會失敗 (422 Unprocessable Entity)
    """
    user_data = {"email": "test@example.com", "password": "password", "gender": "other"}
    response = client.post("/register", data=user_data)
    assert response.status_code == 422

def test_register_with_invalid_zodiac_sign_fails():
    """
    測試情境：提供超出範圍的 zodiac_sign_9，應會失敗 (422 Unprocessable Entity)
    """
    user_data = {"email": "test@example.com", "password": "password", "zodiac_sign_9": 10}
    response = client.post("/register", data=user_data)
    assert response.status_code == 422