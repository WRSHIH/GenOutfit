import pytest
from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
import os
import sys
import base64
import uuid
# 假設您的專案結構，從測試目錄導入被測模組
from PIL import Image


    
# 將專案根目錄添加到 Python 路徑中
# --- 1. 環境設定：確保能找到專案根目錄的模組 ---

# 確保 genoutfit_api 和 tests 在同一個根目錄下
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..')))

# --- 2. 匯入：從您的應用程式中匯入必要的元件 ---
from genoutfit_api.app import clothe_image
from genoutfit_api.run import app as main_app # 匯入主 app 並重新命名，避免混淆
from genoutfit_api.utilities.auth import oauth2_scheme, get_current_user_uuid
from genoutfit_api.utilities.database import get_mongo_db
from genoutfit_api.utilities.config import settings
from genoutfit_api.utilities.logger_config import logger
from genoutfit_api.app.clothe_image import router as clothe_image_router
from genoutfit_api.app.clothe_image import parse_and_analyze_images
# 為了 monkeypatch，我們需要匯入 settings
from genoutfit_api.utilities import config as settings_module

import genoutfit_api.app.clothe_image as clothe_image


# --- 3. 測試設定：定義常數和模擬物件 ---
TEST_USER_UUID = "test-user-for-clothe-upload"
TEST_UPLOAD_DIR = "./test_temp_uploads"
TEST_IMAGE_FILE_NAME = "clothe.jpg"
#TEST_IMAGE_FILE_NAME = "pants.jpg"
TEST_IMAGE_PATH = os.path.join("genoutfit_api", "tests", "data", TEST_IMAGE_FILE_NAME)
if not os.path.isfile(TEST_IMAGE_PATH):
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


def override_get_current_user_uuid():
    return TEST_USER_UUID

# --- Mocking and Test Setup ---


@pytest.fixture(autouse=True)
def setup_teardown(monkeypatch, tmp_path): 
    """
    在每個測試前後執行，自動設定環境並在結束後清理。
    - 使用 monkeypatch 修改設定。
    - 使用 tmp_path 管理臨時檔案。
    """
    # 1. 將上傳目錄指向由 tmp_path 創建的臨時目錄
    monkeypatch.setattr(clothe_image.settings, 'OUTFIT_IMAGE_DIR', str(tmp_path))
    
    # 2. 模擬 get_clothe_parser_prompt 函式，避免讀取真實檔案
    def mock_get_prompt():
        return "Analyze this image."
    monkeypatch.setattr(clothe_image, 'get_clothe_parser_prompt', mock_get_prompt)

    # 執行測試
    yield
    # 測試結束後，pytest 會自動清理 tmp_path 和 monkeypatch

@pytest.fixture
def client():
    """
    為每個測試提供一個乾淨且完整配置的 TestClient。
    這個 fixture 會徹底覆寫身份驗證，不再需要提供 Authorization 標頭。
    """
    # 1. 建立一個全新的 FastAPI 應用程式實例，確保測試隔離
    app = FastAPI()

    # 2. 覆寫 oauth2_scheme，使其直接返回測試用的 token
    #    這會完全跳過 Authorization 標頭的檢查。
    app.dependency_overrides[oauth2_scheme] = lambda: TEST_USER_UUID  # 返回一個假的 token

    # 3. 覆寫 get_current_user_uuid，使其使用假的 token 並返回測試用的 user_uuid
    #    現在 get_current_user_uuid 不會再觸發 OAuth2PasswordBearer 的檢查。
    app.dependency_overrides[get_current_user_uuid] = override_get_current_user_uuid

    # 4. 也可以覆寫其他依賴，例如資料庫
    app.dependency_overrides[get_mongo_db] = lambda: MockDatabase()

    # 5. 將包含 /clothes 的路由掛載到這個已經配置好覆寫的 app 上
    app.include_router(clothe_image_router, prefix="/images")
    
    # 6. 使用 yield 將基於新 app 的 TestClient 交給測試函式
    yield TestClient(app)
    
    # 7. 測試結束後，清理覆寫
    app.dependency_overrides.clear()


# --- Test Cases ---

def test_upload_clothe_image_success(client):
    """
    測試成功上傳一張圖片。
    注意：因為 client fixture 已經覆寫了驗證，所以不再需要 headers。
    """
    file_name = "clothe.jpg"
    test_image_path = os.path.join("genoutfit_api", "tests", "data", file_name)
    assert os.path.exists(test_image_path)

    with open(test_image_path, 'rb') as f:
        files = [('files', (file_name, f, 'image/jpeg'))]
        # 直接發送請求，不需要 headers
        response = client.post("/images/clothes", files=files)

    # 驗證響應
    assert response.status_code == 201, f"API returned an error: {response.json()}"
    data = response.json()
    assert data["message"] == "File processing complete."
    assert len(data["results"]) == 1
    
    result = data["results"][0]
    assert result["filename"] == os.path.join(TEST_IMAGE_PATH, f"{TEST_IMAGE_FILE_NAME[ :-4]}_processed{TEST_IMAGE_FILE_NAME[-4:]}")
    assert result["status"] == "processed"
    assert "document_id" in result
    assert "analysis" in result
    assert isinstance(uuid.UUID(result["document_id"], version=4), uuid.UUID)

    # 驗證文件是否已創建在由 monkeypatch 設定的臨時目錄中
    user_upload_dir = os.path.join(settings.OUTFIT_IMAGE_DIR, TEST_USER_UUID)
    assert os.path.isdir(user_upload_dir)
    
    # 處理後的檔案現在是 .png 格式
    uploaded_files = os.listdir(user_upload_dir)
    assert len(uploaded_files) == 1 # remove() 之後只儲存處理過的檔案
    assert any(f.endswith('_processed.png') for f in uploaded_files)

def test_upload_non_image_file(monkeypatch, tmp_path):
    """
    測試上傳非支援格式文件時，應被正確處理。
    """
    # 使用 tmp_path 創建一個臨時文本文件，避免污染專案目錄
    non_image_file = tmp_path / "test.txt"
    non_image_file.write_text("this is not an image")
    
    monkeypatch.setattr(clothe_image.settings, 'OUTFIT_IMAGE_DIR', str(tmp_path))
    #file_name = "pants.jpg"
    file_name = "clothe.jpg"
    test_file_path = os.path.join("genoutfit_api", "tests", "data", file_name)
    

    with open(non_image_file, "rb") as txt_f, open(test_file_path, 'rb') as img_f:
        files = [
            ('files', ('test.txt', txt_f, 'text/plain')),
            ('files', ('clothe.jpg', img_f, 'image/jpeg'))
        ]
        # 您的 API 端點會檢查 content_type，所以 text/plain 會被拒絕
        response = client.post("/clothes", files=files)

    # 根據您的 API 邏邊，不支援的格式會引發 415 錯誤
    assert response.status_code == 415
    data = response.json()
    assert "Unsupported file format: text/plain" in data["detail"]
    

def test_parse_single_image(monkeypatch, tmp_path):
    """
    測試 parse_and_analyze_images 函式。
    - 使用 monkeypatch 修改圖片儲存目錄。
    - 使用 tmp_path 提供一個暫存目錄。
    """
    
    results = None
    with open(TEST_IMAGE_PATH, "rb") as image_file:
        
        image_base64 = base64.b64encode(image_file.read()).decode('utf-8')
    
        # 準備測試資料
        test_files = [
            {
                "filename": TEST_IMAGE_PATH,
                # 確保這個路徑是正確的
                "contents": image_base64
            }
        ]
        user_uuid = "test_user_uuid_for_pytest"

        # 執行函式
        results = parse_and_analyze_images(test_files, user_uuid)

    # 斷言結果
    assert isinstance(results, list)
    assert len(results) == 1

    assert results[0]["filename"] == TEST_IMAGE_PATH
    assert results[0]["status"] == "processed"
    
    print(f"\nTest results: {results}")
