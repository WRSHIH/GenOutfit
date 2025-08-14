import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from passlib.context import CryptContext
from datetime import datetime

# 引入我們要測試的 router 和相關的 dependency
from genoutfit_api.app.login import router as login_router
from genoutfit_api.utilities.database import get_mongo_db

# --- 模擬資料庫與設定 ---

# 使用一個簡單的 list 來模擬記憶體中的資料庫集合
fake_users_db_collection = []
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
TEST_USER_EMAIL = "test@example.com"
TEST_USER_PASSWORD = "a_strong_password"

# 模擬 Pymongo 的 Collection 物件
class MockMongoCollection:
    def find_one(self, query):
        email_to_find = query.get("email")
        for user in fake_users_db_collection:
            if user.get("email") == email_to_find:
                return user
        return None

    def update_one(self, filter_query, update_data):
        # 模擬更新操作，找到使用者並更新其欄位
        uuid_to_find = filter_query.get("uuid")
        for user in fake_users_db_collection:
            if user.get("uuid") == uuid_to_find:
                user.update(update_data.get("$set", {}))
                return

# 模擬 Pymongo 的 Database 物件
class MockDatabase:
    @property
    def users(self):
        return MockMongoCollection()

# 建立假的 dependency 函式來覆寫原始的相依性
async def override_get_mongo_db():
    return MockDatabase()

# --- 測試設定 ---

app = FastAPI()
app.include_router(login_router)
app.dependency_overrides[get_mongo_db] = override_get_mongo_db
client = TestClient(app)

# 使用 pytest fixture，在每個測試前準備好一個已註冊的使用者
@pytest.fixture(autouse=True)
def setup_test_user(monkeypatch):
    # 清空假資料庫
    fake_users_db_collection.clear()
    
    # 準備一個已註冊的使用者
    hashed_password = pwd_context.hash(TEST_USER_PASSWORD)
    fake_users_db_collection.append({
        "uuid": "test-user-uuid-123",
        "email": TEST_USER_EMAIL,
        "password": hashed_password,
        "login_time": None # 確保初始狀態
    })

    # 修正：修補函式被使用的模組 (genoutfit_api.app.login)
    monkeypatch.setattr("genoutfit_api.app.login.create_access_token", lambda data: "fake_access_token")
    monkeypatch.setattr("genoutfit_api.app.login.create_refresh_token", lambda data: "fake_refresh_token")
    
    yield
    
    # 測試結束後清理
    fake_users_db_collection.clear()

# --- 測試案例 ---

def test_login_successfully():
    """
    測試情境：提供正確的 email 和 password，應能成功登入
    """
    # 準備 (Arrange)
    login_data = {"username": TEST_USER_EMAIL, "password": TEST_USER_PASSWORD}

    # 執行 (Act)
    response = client.post("/login", data=login_data)

    # 斷言 (Assert)
    assert response.status_code == 200
    response_data = response.json()
    
    # 1. 驗證回傳的 token
    assert response_data["access_token"] == "fake_access_token"
    assert response_data["refresh_token"] == "fake_refresh_token"
    assert response_data["token_type"] == "bearer"

    # 2. 驗證資料庫中的 login_time 已被更新
    logged_in_user = fake_users_db_collection[0]
    assert "login_time" in logged_in_user
    assert isinstance(logged_in_user["login_time"], datetime)

def test_login_with_wrong_password_fails():
    """
    測試情境：提供錯誤的密碼，應會登入失敗
    """
    login_data = {"username": TEST_USER_EMAIL, "password": "wrong_password"}
    response = client.post("/login", data=login_data)
    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect email or password"}

def test_login_with_nonexistent_user_fails():
    """
    測試情境：提供不存在的 email，應會登入失敗
    """
    login_data = {"username": "nonexistent@example.com", "password": "any_password"}
    response = client.post("/login", data=login_data)
    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect email or password"}