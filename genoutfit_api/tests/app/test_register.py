import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI

# 引入我們要測試的 router
from genoutfit_api.app.register import router as register_router
# 引入我們要覆寫的資料庫相依性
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

# 建立一個 FastAPI 應用程式實例專門用於測試
app = FastAPI()
app.include_router(register_router)

# 應用相依性覆寫：告訴 app 在測試期間，遇到 get_mongo_db 就改用我們的 override_get_mongo_db
app.dependency_overrides[get_mongo_db] = override_get_mongo_db

# 建立 TestClient
client = TestClient(app)

# 使用 pytest fixture，確保每個測試函式執行前都會清空假資料庫，避免測試間互相干擾
@pytest.fixture(autouse=True)
def clean_db_before_each_test():
    fake_users_db_collection.clear()
    yield
    fake_users_db_collection.clear()


# --- 測試案例 ---

def test_register_user_successfully():
    """
    測試情境：使用者成功註冊
    """
    # 準備 (Arrange)
    user_data = {
        "username": "testuser",
        "email": "test@example.com",
        "password": "a_strong_password",
        "birthday": "2000-01-01",
        "gender": "male",
        "zodiac_sign_9": "Capricorn"
    }

    # 執行 (Act)
    # 將 json=user_data 改為 data=user_data，以模擬 application/x-www-form-urlencoded 請求
    response = client.post("/register", data=user_data)

    # 斷言 (Assert)
    assert response.status_code == 201
    response_data = response.json()
    assert response_data["message"] == "User registered successfully"
    assert "user_uuid" in response_data
    assert len(fake_users_db_collection) == 1
    assert fake_users_db_collection[0]["email"] == "test@example.com"
    # 驗證密碼已被雜湊，而不是以明文儲存
    assert fake_users_db_collection[0]["password"] != "a_strong_password"


def test_register_with_existing_email_fails():
    """
    測試情境：使用已存在的 email 註冊，應會失敗
    """
    # 準備 (Arrange)：先在假資料庫中放入一個使用者
    existing_user = {
        "username": "existinguser",
        "email": "existing@example.com",
        "password": "hashed_password_123",
        "uuid": "some-uuid"
    }
    fake_users_db_collection.append(existing_user)

    # 準備要註冊的新使用者資料，但使用相同的 email
    new_user_data = {
        "username": "newuser",
        "email": "existing@example.com",
        "password": "another_password"
    }

    # 執行 (Act)
    # 同樣，將 json=new_user_data 改為 data=new_user_data
    response = client.post("/register", data=new_user_data)

    # 斷言 (Assert)
    assert response.status_code == 400
    assert response.json() == {"detail": "Email already registered"}
    # 確保沒有新的使用者被加入到資料庫中
    assert len(fake_users_db_collection) == 1