import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from pathlib import Path
import io

# 引入我們要測試的 router 和相關的 dependency
from genoutfit_api.app.person_image import router as person_image_router
from genoutfit_api.utilities.database import get_mongo_db
from genoutfit_api.utilities.auth import get_current_user_uuid
from genoutfit_api.utilities import config

# --- 模擬資料庫與設定 ---

fake_users_db_collection = []
TEST_USER_UUID = "test-user-uuid-456"
TEST_IMAGE_PATH = Path(__file__).parent.parent / "data" / "person.png"

# 模擬 Pymongo 的 Collection 物件
class MockMongoCollection:
    # 新增：模擬 find_one 以支援 GET 端點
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
app.include_router(person_image_router)
app.dependency_overrides[get_mongo_db] = override_get_mongo_db
app.dependency_overrides[get_current_user_uuid] = override_get_current_user_uuid

client = TestClient(app)

# 使用 pytest fixture，在每個測試前準備好環境
@pytest.fixture
def setup_test_environment(monkeypatch, tmp_path: Path):
    fake_users_db_collection.clear()
    fake_users_db_collection.append({"uuid": TEST_USER_UUID, "front_image": None})

    fake_removed_bg_content = b"fake_image_data_no_bg"
    monkeypatch.setattr("genoutfit_api.app.person_image.remove", lambda data: fake_removed_bg_content)

    monkeypatch.setattr(config.settings, 'OUTFIT_IMAGE_DIR', str(tmp_path))
    
    yield {
        "removed_bg_content": fake_removed_bg_content,
        "tmp_path": tmp_path
    }
    
    fake_users_db_collection.clear()

# --- POST 測試案例 ---

def test_upload_person_image_successfully(setup_test_environment):
    """
    測試情境：使用真實的圖片檔案成功上傳
    """
    # 準備 (Arrange)
    fake_removed_bg_content = setup_test_environment["removed_bg_content"]
    
    # 檢查測試圖片是否存在
    if not TEST_IMAGE_PATH.is_file():
        pytest.fail(f"Test image not found at: {TEST_IMAGE_PATH}")

    # 使用真實的測試圖片檔案
    with open(TEST_IMAGE_PATH, "rb") as f:
        # 執行 (Act)
        response = client.post("/person", files={"file": ("person.png", f, "image/png")})

    # 斷言 (Assert)
    assert response.status_code == 200
    
    # 驗證檔案系統
    expected_dir = Path(config.settings.OUTFIT_IMAGE_DIR) / TEST_USER_UUID
    expected_file_path = expected_dir / "front_image.png"
    assert expected_file_path.read_bytes() == fake_removed_bg_content

    # 驗證資料庫
    user_in_db = fake_users_db_collection[0]
    assert user_in_db["front_image"] == str(expected_file_path)

    # 驗證 API 回應
    response_data = response.json()
    assert response_data["message"] == "File processed and uploaded successfully"
    assert response_data["file_path"] == str(expected_file_path)

def test_upload_with_unsupported_file_type(setup_test_environment):
    """
    測試情境：上傳一個不支援的檔案格式 (e.g., text/plain)
    """
    fake_file = ("test.txt", io.BytesIO(b"some text"), "text/plain")
    response = client.post("/person", files={"file": fake_file})
    assert response.status_code == 415
    assert "Unsupported file type" in response.json()["detail"]

def test_upload_unauthorized():
    """
    測試情境：未提供 token，應會失敗 (401 Unauthorized)
    """
    unauthorized_app = FastAPI()
    unauthorized_app.include_router(person_image_router)
    unauthorized_client = TestClient(unauthorized_app)
    
    fake_file = ("test.png", io.BytesIO(b""), "image/png")
    response = unauthorized_client.post("/person", files={"file": fake_file})
    
    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}

def test_upload_with_rembg_error(setup_test_environment, monkeypatch):
    """
    測試情境：rembg 處理過程中發生錯誤
    """
    # 覆寫 monkeypatch，讓 rembg.remove 拋出例外
    monkeypatch.setattr("genoutfit_api.app.person_image.remove", lambda data: (_ for _ in ()).throw(Exception("Rembg failed")))
    
    with open(TEST_IMAGE_PATH, "rb") as f:
        response = client.post("/person", files={"file": ("person.png", f, "image/png")})

    assert response.status_code == 500
    assert "An error occurred during file processing" in response.json()["detail"]

# --- 新增：GET 測試案例 ---

def test_download_person_image_successfully(setup_test_environment):
    """
    測試情境：成功下載已存在的圖片
    """
    # 準備 (Arrange)
    tmp_path = setup_test_environment["tmp_path"]
    fake_image_content = b"this is the image content"
    
    # 在暫存目錄中建立一個假圖片，並更新資料庫紀錄
    user_image_dir = tmp_path / TEST_USER_UUID
    user_image_dir.mkdir()
    image_path = user_image_dir / "front_image.png"
    image_path.write_bytes(fake_image_content)
    
    fake_users_db_collection[0]["front_image"] = str(image_path)

    # 執行 (Act)
    response = client.get("/person")

    # 斷言 (Assert)
    assert response.status_code == 200
    assert response.content == fake_image_content
    assert response.headers["content-type"] == "image/png"

def test_download_image_not_found_in_db(setup_test_environment):
    """
    測試情境：資料庫中沒有圖片路徑，應回傳 404
    """
    # 準備 (Arrange) - fixture 預設就是沒有 front_image 路徑
    
    # 執行 (Act)
    response = client.get("/person")

    # 斷言 (Assert)
    assert response.status_code == 404
    assert response.json() == {"detail": "Person image not found."}

def test_download_image_not_found_on_disk(setup_test_environment):
    """
    測試情境：資料庫有路徑但檔案不存在，應回傳 404
    """
    # 準備 (Arrange)
    tmp_path = setup_test_environment["tmp_path"]
    non_existent_path = tmp_path / TEST_USER_UUID / "non_existent.png"
    fake_users_db_collection[0]["front_image"] = str(non_existent_path)

    # 執行 (Act)
    response = client.get("/person")

    # 斷言 (Assert)
    assert response.status_code == 404
    assert response.json() == {"detail": "Image file not found on server."}