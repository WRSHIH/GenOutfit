import os
import requests
import time
import logging
from enum import Enum


# 初始化 logger
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger(__name__)


class TryOnInfo():
    """
    用於存儲虛擬試衣任務的相關資訊。
    包括任務 ID、狀態 URL、生成的圖片 URL 以及錯誤訊息。
    """
    def __init__(self):
        self.task_id = None
        self.status_url = None
        self.token = None
        self.error_message = None

class ClothType(Enum):
    UPPER = "upper"
    LOWER = "lower"
    FULL_SET = "full_set"
    COMBO = "combo"

class VirtualTryOn:
    API_BASE_URL = "https://platform.fitroom.app/api/tryon/v2/tasks"
    POLL_INTERVAL_SECONDS = 5
    POLL_TIMEOUT_SECONDS = 180

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("API key is required")
        self.api_key = api_key

    def create_try_on_task(
        self,
        model_image_path: str,
        cloth_image_path: str,
        cloth_type: str = "upper",
        lower_cloth_image_path: str = None,
        hd_mode: bool = False,
    ) -> TryOnInfo | None:
        """
        建立 try-on 任務，支援 single 與 combo 模式。
        回傳 task_id 或 None
        """
        try_on_info = TryOnInfo()
        files = {}
        opened_files = []
        headers = {"X-API-KEY": self.api_key}
        data = {
            "cloth_type": cloth_type.value,
            "hd_mode": str(hd_mode).lower(),
        }
        try:
            if not model_image_path or not cloth_image_path:
                logger.error("Model image path or cloth image path is missing.")
                return None
            files["model_image"] = open(model_image_path, "rb")
            opened_files.append(files["model_image"])
            files["cloth_image"] = open(cloth_image_path, "rb")
            opened_files.append(files["cloth_image"])
            if cloth_type == "combo" and lower_cloth_image_path:
                files["lower_cloth_image"] = open(lower_cloth_image_path, "rb")
                opened_files.append(files["lower_cloth_image"])
                
            response = requests.post(self.API_BASE_URL, headers=headers, files=files, data=data)
            result = response.json()
            logger.info("Create try-on task response: %s", result)
            if response.status_code == 200 and "task_id" in result and result.get("status", None) == "CREATED":
                try_on_info.task_id = result.get("task_id")
                try_on_info.status_url = f"{self.API_BASE_URL}/{try_on_info.task_id}"
                try_on_info.token = self.api_key
            else:
                logger.error("Create task failed: {result}")
                try_on_info.error_message = result.get("message", "Unknown error")
        except Exception as e:
            logger.error("Exception occurred while creating try-on task: %s", e)
            try_on_info.error_message = str(e)
        finally:
            for f in opened_files:
                try:
                    f.close()
                except Exception:
                    pass
            
            return try_on_info

    def get_try_on_image(self, task_id: str) -> str | None:
        """
        輪詢取得任務狀態，最後取得 try-on 結果的 image url (download_signed_url)
        """
        status_url = f"{self.API_BASE_URL}/{task_id}"
        headers = {"X-API-KEY": self.api_key}
        start_time = time.time()
        while time.time() - start_time < self.POLL_TIMEOUT_SECONDS:
            resp = requests.get(status_url, headers=headers)
            if resp.status_code != 200:
                logger.error("API error: {resp.status_code} {resp.text}")
                return None
            result = resp.json()
            status = result.get("status")
            progress = result.get("progress", 0)
            logger.info("Task status: %s, progress: %s", status, progress )
            if status == "COMPLETED":
                image_url = result.get("download_signed_url")
                if image_url:
                    return image_url
                else:
                    logger.error("No image url found in result.")
                    return None
            elif status == "FAILED":
                error_msg = result.get("error(", "Unknown error(")
                logger.error("Task failed:%s", error_msg)
                return None
            else:
                time.sleep(self.POLL_INTERVAL_SECONDS)
        logger.error("Polling timeout.")
        return None

if __name__ == "__main__":
    # 測試用參數
    api_key = "59c3a31c90384770989aaabda4ef04b739a97b12b2e6d599a6c559b8b00a3d40"
    base_dir = os.path.join(os.getcwd(), "genoutfit_api", "tests", "data")
    model_image = os.path.join(base_dir, "female.png")
    cloth_image = os.path.join(base_dir, "cloth.jpg")
    dress_image = os.path.join(base_dir, "dress.jpg")
    lower_cloth_image = os.path.join(base_dir, "pants.jpg")  # 若有 combo 測試

    vto = VirtualTryOn(api_key)
    
    vto = VirtualTryOn(api_key)
    task_id = "MKtT8D6cdbDqNzne1pQZ"
    if task_id:
        image_url = vto.get_try_on_image(task_id)
        print("Result image url:", image_url)
    else:
        print("Create task failed.")


    # # 上衣服模式
    # logger.error("Single clothing(upper) try-on:")
    # task_id = vto.create_try_on_task(model_image, dress_image, cloth_type=ClothType.UPPER)
    # if task_id:
    #     image_url = vto.get_try_on_image(task_id)
    #     logger.error("Result image url:%s", image_url)
    # else:
    #     logger.error("Create task failed.")

    
    
    # # 單件衣服模式
    # logger.error("Single clothing(dress) try-on:")
    # task_id = vto.create_try_on_task(model_image, dress_image, cloth_type=ClothType.FULL_SET)
    # if task_id:
    #     image_url = vto.get_try_on_image(task_id)
    #     logger.error("Result image url:", image_url)
    # else:
    #     logger.error("Create task failed.")
    
    
    # combo 模式
    # logger.error("\nCombo clothing try-on:")
    # if os.path.exists(lower_cloth_image):
    #     try_on_info = vto.create_try_on_task(
    #         model_image, cloth_image, cloth_type=ClothType.COMBO, lower_cloth_image_path=lower_cloth_image
    #     )
    #     if task_id:
    #         image_url = vto.get_try_on_image(task_id)
    #         logger.error("Result image url:%s", image_url)
    #     else:
    #         logger.error("Create combo task failed.")
    # else:
    #     logger.error("No lower_cloth_image found for combo test.")
        