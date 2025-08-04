import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from passlib.context import CryptContext

# 引入我們要測試的 router 和相關的 dependency
from genoutfit_api.app.change_password import router as change_password_router
from utilities.database import get_mongo_db
from utilities.auth import get_current_user_uuid, create_access_token

# --- 模擬資料庫與設定 ---

fake_users_db_collection = []
TEST_USER_UUID = "test-user-uuid-for-password-change"
CURRENT_PASSWORD = "current_secure_password"
NEW_PASSWORD = "new_very_secure_password"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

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
app.dependency_overrides[get_mongo_db] = override_get_mongo_db
app.dependency_overrides[get_current_user_uuid] = override_get_current_user_uuid

client = TestClient(app)

# 使用 pytest fixture，在每個需要認證的測試前準備好環境
@pytest.fixture(autouse=True)
def setup_test_environment():
    fake_users_db_collection.clear()
    hashed_password = pwd_context.hash(CURRENT_PASSWORD)
    fake_users_db_collection.append({
        "uuid": TEST_USER_UUID,
        "email": "testpass@example.com",
        "password": hashed_password
    })
    yield
    fake_users_db_collection.clear()

# 建立一個認證標頭，供需要登入的測試使用
auth_headers = {"Authorization": f"Bearer {create_access_token(data={'sub': TEST_USER_UUID})}"}

# --- 測試案例 ---

def test_change_password_successfully():
    """
    測試情境：提供正確的舊密碼和有效的新密碼，應能成功變更
    """
    payload = {
        "current_password": CURRENT_PASSWORD,
        "new_password": NEW_PASSWORD
    }
    # 修正：在請求中加入認證標頭
    response = client.post("/password", json=payload, headers=auth_headers)
    
    assert response.status_code == 200
    assert response.json() == {"message": "Password updated successfully"}
    
    # 驗證資料庫中的密碼是否真的被更新
    user_in_db = fake_users_db_collection[0]
    assert pwd_context.verify(NEW_PASSWORD, user_in_db["password"])

def test_change_password_with_wrong_current_password():
    """
    測試情境：提供錯誤的舊密碼，應會失敗
    """
    payload = {
        "current_password": "wrong_current_password",
        "new_password": NEW_PASSWORD
    }
    # 修正：在請求中加入認證標頭
    response = client.post("/password", json=payload, headers=auth_headers)
    
    assert response.status_code == 400
    assert "Incorrect current password" in response.json()["detail"]

def test_change_password_with_invalid_new_password():
    """
    測試情境：提供的新密碼太短，應會失敗 (422 Unprocessable Entity)
    """
    payload = {
        "current_password": CURRENT_PASSWORD,
        "new_password": "short" # 少於 6 個字元
    }
    # 修正：在請求中加入認證標頭
    response = client.post("/password", json=payload, headers=auth_headers)
    
    assert response.status_code == 422
    # 可以在這裡進一步驗證 Pydantic 的錯誤訊息

def test_change_password_unauthorized():
    """
    測試情境：未提供 token，應會失敗 (401 Unauthorized)
    """
    # 為了這個測試，我們需要移除 get_current_user_uuid 的覆寫，
    # 以便測試原始的、會檢查 token 的依賴。
    original_override = app.dependency_overrides.pop(get_current_user_uuid, None)

    try:
        # 提供一個可以通過 Pydantic 驗證的 payload
        payload = {
            "current_password": "any_valid_password",
            "new_password": "another_valid_password"
        }
        response = client.post("/password", json=payload)
        
        # 現在斷言應該會成功
        assert response.status_code == 401
        assert response.json() == {"detail": "Not authenticated"}
    finally:
        # 測試結束後，恢復覆寫，以免影響其他測試
        if original_override:
            app.dependency_overrides[get_current_user_uuid] = original_override