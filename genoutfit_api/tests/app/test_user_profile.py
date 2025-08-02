import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI, Depends

# 引入我們要測試的 router 和相關的 dependency
from genoutfit_api.app.user_profile import router as user_profile_router
from genoutfit_api.utilities.database import get_mongo_db
from genoutfit_api.utilities.auth import get_current_user_uuid

# --- 模擬資料庫與設定 ---

# 使用一個簡單的 list 來模擬記憶體中的資料庫集合
fake_users_db_collection = []
TEST_USER_UUID = "test-user-uuid-123"

# 模擬 Pymongo 的 Collection 物件
class MockMongoCollection:
    def find_one(self, query):
        uuid_to_find = query.get("uuid")
        for user in fake_users_db_collection:
            if user.get("uuid") == uuid_to_find:
                return user
        return None

    def update_one(self, filter_query, update_data):
        # 模擬 update_one 的回傳物件
        class UpdateResult:
            def __init__(self, matched_count):
                self.matched_count = matched_count
        
        user = self.find_one(filter_query)
        if user:
            user.update(update_data["$set"])
            return UpdateResult(matched_count=1)
        return UpdateResult(matched_count=0)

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
app.include_router(user_profile_router, prefix="/user")

# 覆寫資料庫和使用者認證的 dependency
app.dependency_overrides[get_mongo_db] = override_get_mongo_db
app.dependency_overrides[get_current_user_uuid] = override_get_current_user_uuid
client = TestClient(app)

# 使用 pytest fixture，在每個測試前準備好一個已註冊的使用者
@pytest.fixture(autouse=True)
def setup_test_user():
    fake_users_db_collection.clear()
    existing_user = {
        "uuid": TEST_USER_UUID,
        "username": "initial_name",
        "email": "test@example.com",
        "password": "hashed_password"
    }
    fake_users_db_collection.append(existing_user)
    yield
    fake_users_db_collection.clear()

# --- 測試案例 ---

def test_update_profile_successfully():
    """
    測試情境：成功更新 username 和 gender
    """
    update_payload = {
        "username": "new_username",
        "gender": "female"
    }
    response = client.patch("/user/profile", json=update_payload)
    
    assert response.status_code == 200
    response_data = response.json()
    assert response_data["username"] == "new_username"
    assert response_data["gender"] == "female"
    assert response_data["email"] == "test@example.com" # 確保其他資料不變

def test_update_profile_with_invalid_zodiac_sign_fails():
    """
    測試情境：傳入無效的 zodiac_sign_9，應會失敗 (422)
    """
    update_payload = {"zodiac_sign_9": 0}
    response = client.patch("/user/profile", json=update_payload)
    assert response.status_code == 422

def test_update_profile_with_empty_payload_fails():
    """
    測試情境：傳入空的 JSON 物件，應會失敗 (400)
    """
    response = client.patch("/user/profile", json={})
    assert response.status_code == 400
    assert response.json() == {"detail": "No update data provided"}

def test_get_profile_of_nonexistent_user_fails():
    """
    測試情境：如果 token 中的 uuid 在資料庫中找不到 (雖然不太可能)，應會失敗 (404)
    """
    # 透過覆寫 dependency 來模擬一個無效的 UUID
    app.dependency_overrides[get_current_user_uuid] = lambda: "non-existent-uuid"
    
    update_payload = {"username": "any_name"}
    response = client.patch("/user/profile", json=update_payload)
    
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}

    # 測試結束後恢復原始的 dependency override
    app.dependency_overrides[get_current_user_uuid] = override_get_current_user_uuid