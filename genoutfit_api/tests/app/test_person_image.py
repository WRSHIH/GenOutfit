import sys
import os
import pytest
from fastapi.testclient import TestClient
from pathlib import Path
import io

# --- 1. 環境設定：確保能找到專案根目錄的模組 ---
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# --- 2. 匯入：從您的應用程式中匯入必要的元件 ---
from genoutfit_api.run import app as main_app # 匯入主 app 並重新命名，避免混淆
from genoutfit_api.app.person_image import router as person_image_router
from genoutfit_api.utilities.database import get_mongo_db
from genoutfit_api.utilities.auth import get_current_user_uuid
from genoutfit_api.utilities import config

# --- 3. 測試設定：定義常數和模擬物件 ---
TEST_USER_UUID = "test-user-uuid-12345"
TEST_IMAGE_PATH = Path(__file__).parent.parent / "data" / "person.png"
if not TEST_IMAGE_PATH.is_file():
    pytest.fail(f"Test image not found at: {TEST_IMAGE_PATH}")

fake_users_db_collection = []

class MockMongoCollection:
    """模擬 Pymongo Collection。"""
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

class MockDatabase:
    """模擬 Pymongo Database。"""
    @property
    def users(self):
        return MockMongoCollection()

# --- 4. 核心 Fixture：設定測試環境 ---
@pytest.fixture
def client(tmp_path, monkeypatch):
    """
    一個功能強大的 fixture，為每個測試提供一個乾淨且完整配置的 TestClient。
    這個 fixture 會模擬一個已登入的使用者。
    """
    # 1. 將路由掛載到主 app 上
    main_app.include_router(person_image_router)

    # 2. 每次執行前都清理並準備假資料庫
    fake_users_db_collection.clear()
    fake_users_db_collection.append({"uuid": TEST_USER_UUID, "front_image": None})

    # 3. 使用 monkeypatch 模擬外部依賴
    mock_removed_bg_content = b"fake-removed-background-image-data"
    monkeypatch.setattr("genoutfit_api.app.person_image.remove", lambda data: mock_removed_bg_content)
    monkeypatch.setattr(config.settings, 'OUTFIT_IMAGE_DIR', str(tmp_path))

    # 4. 使用 dependency_overrides 覆寫 FastAPI 內部依賴
    main_app.dependency_overrides[get_mongo_db] = lambda: MockDatabase()
    main_app.dependency_overrides[get_current_user_uuid] = lambda: TEST_USER_UUID
    
    # 5. 使用 yield 將 TestClient 交給測試函式
    yield TestClient(main_app)
    
    # 6. 測試結束後，清理所有覆寫，確保測試之間互不干擾
    main_app.dependency_overrides.clear()
    # 移除路由，避免重複掛載的錯誤
    main_app.routes = [route for route in main_app.routes if route.path not in [r.path for r in person_image_router.routes]]


# --- 5. 測試案例 ---

# === POST /person ===
def test_upload_person_image_successfully(client):
    """測試情境：成功上傳一個支援格式的圖片。"""
    with open(TEST_IMAGE_PATH, "rb") as f:
        response = client.post("/person", files={"file": ("person.png", f, "image/png")})

    assert response.status_code == 200
    response_data = response.json()
    
    # 驗證檔案系統
    expected_file_path = Path(config.settings.OUTFIT_IMAGE_DIR) / TEST_USER_UUID / "front_image.png"
    assert expected_file_path.exists()
    assert expected_file_path.read_bytes() == b"fake-removed-background-image-data"

    # 驗證資料庫
    assert fake_users_db_collection[0]["front_image"] == str(expected_file_path)

    # 驗證 API 回應
    assert response_data["message"] == "File processed and uploaded successfully"
    assert response_data["file_path"] == str(expected_file_path)

def test_upload_with_unsupported_file_type(client):
    """測試情境：上傳一個不支援的檔案格式 (e.g., text/plain)。"""
    fake_file = ("test.txt", io.BytesIO(b"some text"), "text/plain")
    response = client.post("/person", files={"file": fake_file})

    assert response.status_code == 415
    assert "Unsupported file type" in response.json()["detail"]

def test_upload_with_rembg_error(client, monkeypatch):
    """測試情境：rembg 處理過程中發生錯誤。"""
    monkeypatch.setattr("genoutfit_api.app.person_image.remove", lambda data: (_ for _ in ()).throw(Exception("Rembg failed")))
    
    with open(TEST_IMAGE_PATH, "rb") as f:
        response = client.post("/person", files={"file": ("person.png", f, "image/png")})

    assert response.status_code == 500
    assert response.json() == {"detail": "An error occurred during file processing."}

def test_upload_unauthorized():
    """測試情境：未提供有效的 token，應被拒絕。"""
    # 這個測試不使用 client fixture，因此 main_app.dependency_overrides 是空的
    main_app.include_router(person_image_router)
    unauthorized_client = TestClient(main_app)
    
    with open(TEST_IMAGE_PATH, "rb") as f:
        response = unauthorized_client.post("/person", files={"file": ("person.png", f, "image/png")})
    
    assert response.status_code == 401
    # 清理路由
    main_app.routes = [route for route in main_app.routes if route.path not in [r.path for r in person_image_router.routes]]


# === GET /person ===
def test_download_person_image_successfully(client):
    """測試情境：成功下載已存在的圖片。"""
    tmp_path = Path(config.settings.OUTFIT_IMAGE_DIR)
    image_path = tmp_path / TEST_USER_UUID / "front_image.png"
    image_path.parent.mkdir()
    fake_image_content = b"this-is-the-actual-image-content"
    image_path.write_bytes(fake_image_content)
    fake_users_db_collection[0]["front_image"] = str(image_path)
    
    response = client.get("/person")

    assert response.status_code == 200
    assert response.content == fake_image_content
    assert response.headers["content-type"] == "image/png"

def test_download_image_not_found_in_db(client):
    """測試情境：資料庫中沒有圖片路徑，應回傳 404。"""
    # 準備：Fixture 預設的狀態就是沒有 front_image 路徑
    response = client.get("/person")

    assert response.status_code == 404
    assert response.json() == {"detail": "Person image not found."}

def test_download_image_not_found_on_disk(client):
    """測試情境：資料庫有路徑但檔案不存在，應回傳 404。"""
    # 準備：在假資料庫中設定一個不存在的路徑
    tmp_path = Path(config.settings.OUTFIT_IMAGE_DIR)
    non_existent_path = tmp_path / TEST_USER_UUID / "non_existent.png"
    fake_users_db_collection[0]["front_image"] = str(non_existent_path)

    response = client.get("/person")

    assert response.status_code == 404
    assert response.json() == {"detail": "Image file not found on server."}