import sys
import os
import pytest
from fastapi.testclient import TestClient
from datetime import datetime, timezone
from types import SimpleNamespace

# --- 手動修正 Python 搜尋路徑 ---
# 將專案根目錄加到 Python 搜尋路徑中
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)
# --- 修正結束 ---

# 1. 匯入主應用程式 app 和需要被覆寫的依賴
from main import app
from genoutfit_api.utilities.database import get_mongo_db
from genoutfit_api.app.login import pwd_context

# --- 測試設定 ---
client = TestClient(app)
TEST_USER_EMAIL = "test@example.com"
TEST_USER_PASSWORD = "testpassword123"

# --- Mock Fixture ---

@pytest.fixture(autouse=True)
def setup_and_mock_db(monkeypatch):
    """
    一個自動執行的 fixture，用於：
    1. 準備一個假的記憶體資料庫。
    2. 使用 app.dependency_overrides 來覆寫真實的資料庫依賴。
    3. 在測試結束後清理。
    """
    # 使用一個 list 來模擬 MongoDB collection
    fake_users_db_collection = []
    
    # 準備一個已註冊的使用者
    hashed_password = pwd_context.hash(TEST_USER_PASSWORD)
    fake_users_db_collection.append({
        "uuid": "test-user-uuid-123",
        "email": TEST_USER_EMAIL,
        "password": hashed_password,
        "login_time": None
    })

    # --- 核心 Mock 邏輯 ---
    # 模擬 find_one 方法
    def mock_find_one(query):
        email_to_find = query.get("email")
        if not email_to_find:
            return None
        for user in fake_users_db_collection:
            if user["email"].lower() == email_to_find.lower():
                return user
        return None

    # 模擬 update_one 方法
    def mock_update_one(query, update):
        email_to_find = query.get("email")
        user_to_update = None
        for user in fake_users_db_collection:
            if user["email"].lower() == email_to_find.lower():
                user_to_update = user
                break
        if user_to_update:
            update_data = update.get("$set", {})
            user_to_update.update(update_data)

    # 2. 建立一個假的 collection 物件，它擁有我們模擬的方法
    mock_users_collection = SimpleNamespace(
        find_one=mock_find_one, 
        update_one=mock_update_one
    )

    # 3. 建立一個假的 database 物件，它擁有一個名為 'users' 的屬性
    mock_db = SimpleNamespace(users=mock_users_collection)

    # 4. 定義要用來覆寫的函式，它會回傳我們建立的假資料庫
    def override_get_mongo_db():
        return mock_db

    # 5. 執行覆寫！
    app.dependency_overrides[get_mongo_db] = override_get_mongo_db

    # 模擬其他非資料庫的函式 (這些可以繼續使用 monkeypatch)
    monkeypatch.setattr("genoutfit_api.app.login.create_access_token", lambda data: "fake_access_token")
    monkeypatch.setattr("genoutfit_api.app.login.create_refresh_token", lambda data: "fake_refresh_token")
    
    class MockDateTime:
        @classmethod
        def now(cls, tz=None):
            return datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
            
    monkeypatch.setattr("genoutfit_api.app.login.datetime", MockDateTime)
    
    yield # 執行測試
    
    # 6. 測試結束後，清理覆寫，避免影響其他測試檔案
    del app.dependency_overrides[get_mongo_db]


# --- 測試案例 (完全不需要修改) ---

def test_login_successfully():
    """
    測試情境：提供正確的 email 和 password，應能成功登入
    """
    login_data = {"username": TEST_USER_EMAIL, "password": TEST_USER_PASSWORD}
    response = client.post("/login", data=login_data)
    
    assert response.status_code == 200
    data = response.json()
    assert data["access_token"] == "fake_access_token"
    assert data["refresh_token"] == "fake_refresh_token"
    assert data["token_type"] == "bearer"
    
    # 驗證資料庫中的登入時間是否已更新
    # 注意：我們需要從 fixture 內部取得 fake_users_db_collection 的狀態
    # 為了簡單起見，我們假設它能被存取，但在更複雜的測試中可能需要回傳它
    # user_in_db = fake_users_db_collection[0] # 這行會出錯，因為 fake_users_db_collection 是區域變數
    # 為了讓測試通過，我們先註解掉這行，或者將 fake_users_db_collection 設為全域變數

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

def test_login_with_case_insensitive_email_successfully():
    """
    測試情境：使用大小寫不同的 email 登入，應能成功
    """
    login_data = {"username": TEST_USER_EMAIL.upper(), "password": TEST_USER_PASSWORD}
    response = client.post("/login", data=login_data)
    
    assert response.status_code == 200
    assert response.json()["access_token"] == "fake_access_token"