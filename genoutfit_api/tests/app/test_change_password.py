import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from passlib.context import CryptContext

# 引入我們要測試的 router 和相關的 dependency
from genoutfit_api.app.change_password import router as change_password_router
from genoutfit_api.utilities.database import get_mongo_db
from genoutfit_api.utilities.auth import get_current_user_uuid

# --- 模擬資料庫與設定 ---

fake_users_db_collection = []
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
TEST_USER_UUID = "test-user-uuid-123"
CURRENT_PASSWORD = "current_password_123"
NEW_PASSWORD = "new_password_456"

# 模擬 Pymongo 的 Collection 物件
class MockMongoCollection:
    def find_one(self, query):
        uuid_to_find = query.get("uuid")
        for user in fake_users_db_collection:
            if user.get("uuid") == uuid_to_find:
                return user
        return None

    def update_one(self, filter_query, update_data):
        user = self.find_one(filter_query)
        if user:
            user.update(update_data.get("$set", {}))

# 模擬 Pymongo 的 Database 物件
class MockDatabase:
    @property
    def users(self):
        return MockMongoCollection()

# 建立假的 dependency 函式來覆寫原始的相依性
async def override_get_mongo_db():
    return MockDatabase()

async def override_get_current_user_uuid():
    return TEST_USER_UUID

# --- 測試設定 ---

app = FastAPI()
app.include_router(change_password_router)
# 覆寫全域的 dependency
app.dependency_overrides[get_mongo_db] = override_get_mongo_db
app.dependency_overrides[get_current_user_uuid] = override_get_current_user_uuid

client = TestClient(app)

# 使用 pytest fixture，在每個測試前準備好一個已註冊的使用者
@pytest.fixture(autouse=True)
def setup_test_user():
    fake_users_db_collection.clear()
    hashed_password = pwd_context.hash(CURRENT_PASSWORD)
    fake_users_db_collection.append({
        "uuid": TEST_USER_UUID,
        "email": "test@example.com",
        "password": hashed_password
    })
    yield
    fake_users_db_collection.clear()

# --- 測試案例 ---

def test_change_password_successfully():
    """
    測試情境：提供正確的舊密碼和有效的新密碼，應能成功變更
    """
    # 準備 (Arrange)
    payload = {
        "current_password": CURRENT_PASSWORD,
        "new_password": NEW_PASSWORD
    }

    # 執行 (Act)
    response = client.post("/password", json=payload)

    # 斷言 (Assert)
    assert response.status_code == 200
    assert response.json() == {"message": "Password updated successfully"}

    # 驗證資料庫中的密碼確實被更新了
    user_in_db = fake_users_db_collection[0]
    assert pwd_context.verify(NEW_PASSWORD, user_in_db["password"])
    assert not pwd_context.verify(CURRENT_PASSWORD, user_in_db["password"])

def test_change_password_with_wrong_current_password():
    """
    測試情境：提供錯誤的舊密碼，應會失敗
    """
    payload = {
        "current_password": "wrong_current_password",
        "new_password": NEW_PASSWORD
    }
    response = client.post("/password", json=payload)
    assert response.status_code == 400
    assert response.json() == {"detail": "Incorrect current password"}

    # 驗證資料庫中的密碼未被更改
    user_in_db = fake_users_db_collection[0]
    assert pwd_context.verify(CURRENT_PASSWORD, user_in_db["password"])

def test_change_password_with_invalid_new_password():
    """
    測試情境：提供的新密碼太短，應會失敗 (422 Unprocessable Entity)
    """
    payload = {
        "current_password": CURRENT_PASSWORD,
        "new_password": "short" # 少於 6 個字元
    }
    response = client.post("/password", json=payload)
    assert response.status_code == 422
    # 檢查 Pydantic 的驗證錯誤訊息
    assert "new_password" in response.text
    assert "String should have at least 6 characters" in response.text

def test_change_password_unauthorized():
    """
    測試情境：未提供 token，應會失敗 (401 Unauthorized)
    """
    # 建立一個沒有覆寫 get_current_user_uuid 的獨立 app instance 來測試
    unauthorized_app = FastAPI()
    unauthorized_app.include_router(change_password_router)
    unauthorized_app.dependency_overrides[get_mongo_db] = override_get_mongo_db
    # 注意：這裡沒有覆寫 get_current_user_uuid
    
    unauthorized_client = TestClient(unauthorized_app)
    
    payload = {
        "current_password": CURRENT_PASSWORD,
        "new_password": NEW_PASSWORD
    }
    # 不帶 "Authorization" 標頭發送請求
    response = unauthorized_client.post("/password", json=payload)
    
    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}