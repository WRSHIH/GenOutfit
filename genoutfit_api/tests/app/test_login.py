import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from passlib.context import CryptContext

# 引入我們要測試的 router 和相關的 dependency
from genoutfit_api.app.login import router as login_router
from genoutfit_api.utilities.database import get_mongo_db

# --- 模擬資料庫與設定 ---

# 使用一個簡單的 list 來模擬記憶體中的資料庫集合
fake_users_db_collection = []
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# 模擬 Pymongo 的 Collection 物件
class MockMongoCollection:
    def find_one(self, query):
        email_to_find = query.get("email")
        for user in fake_users_db_collection:
            if user.get("email") == email_to_find:
                return user
        return None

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
app.include_router(login_router)
app.dependency_overrides[get_mongo_db] = override_get_mongo_db
client = TestClient(app)

# 使用 pytest fixture，在每個測試前準備好一個已註冊的使用者
@pytest.fixture(autouse=True)
def setup_test_user():
    fake_users_db_collection.clear()
    # 準備一個已存在的使用者
    hashed_password = pwd_context.hash("correct_password")
    existing_user = {
        "username": "testuser",
        "email": "test@example.com",
        "password": hashed_password,
        "uuid": "test-uuid-123"
    }
    fake_users_db_collection.append(existing_user)
    yield
    fake_users_db_collection.clear()


# --- 測試案例 ---

def test_login_successfully():
    """
    測試情境：使用正確的 email 和密碼成功登入
    """
    # 準備 (Arrange)
    # 注意：OAuth2PasswordRequestForm 要求欄位為 username 和 password
    # 我們將 email 填入 username 欄位
    login_data = {
        "username": "test@example.com",
        "password": "correct_password"
    }

    # 執行 (Act)
    response = client.post("/login", data=login_data)

    # 斷言 (Assert)
    assert response.status_code == 200
    response_data = response.json()
    assert "access_token" in response_data
    assert response_data["token_type"] == "bearer"

def test_login_with_wrong_password_fails():
    """
    測試情境：使用錯誤的密碼登入，應會失敗
    """
    # 準備 (Arrange)
    login_data = {
        "username": "test@example.com",
        "password": "wrong_password"
    }

    # 執行 (Act)
    response = client.post("/login", data=login_data)

    # 斷言 (Assert)
    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect email or password"}

def test_login_with_nonexistent_email_fails():
    """
    測試情境：使用不存在的 email 登入，應會失敗
    """
    # 準備 (Arrange)
    login_data = {
        "username": "nonexistent@example.com",
        "password": "any_password"
    }

    # 執行 (Act)
    response = client.post("/login", data=login_data)

    # 斷言 (Assert)
    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect email or password"}