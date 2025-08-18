import os
from jose import jwt
import time
import requests
import base64

from .logger_config import logger


class TryOnInfo():
    """
    用於存儲虛擬試衣任務的相關資訊。
    包括任務 ID、狀態 URL、生成的圖片 URL 以及錯誤訊息。
    """
    def __init__(self):
        self.task_id = None
        self.status_url = None
        self.token = None
        self.image_url = None
        self.error_message = None
    
class VirtualTryOn:
    """
    一個用於與 Kling AI 虛擬試衣服務互動的客戶端類別。

    這個版本不使用 Singleton 模式，每次實例化都會創建一個新物件。
    它處理 JWT 權杖的自動生成與刷新、發起試衣任務以及輪詢任務結果。
    """
    API_BASE_URL = "https://api-beijing.klingai.com/v1/images/kolors-virtual-try-on"
    TOKEN_EXPIRATION_SECONDS = 3600  # 權杖有效期為 30 分鐘
    POLL_INTERVAL_SECONDS = 5       # 輪詢任務狀態的間隔時間 (秒)
    POLL_TIMEOUT_SECONDS = 300      # 輪詢超時時間 (5 分鐘)

    def __init__(self, access_key: str, secret_key: str):
        """
        初始化 VirtualTryOn 客戶端。

        Args:
            access_key (str): 您的 Kling AI ACCESS_KEY。
            secret_key (str): 您的 Kling AI SECRET_KEY。
        """
        if not access_key or not secret_key:
            raise ValueError("ACCESS_KEY 和 SECRET_KEY 皆不可為空。")

        self._access_key = access_key
        self._secret_key = secret_key


        self._token = None
        self._token_generated_time = 0

    def _encode_jwt_token(self) -> str:
        """
        生成一個新的 JWT 權杖。
        """
        headers = {"alg": "HS256", "typ": "JWT"}
        current_time = int(time.time())
        payload = {
            "iss": self._access_key,
            "exp": current_time + self.TOKEN_EXPIRATION_SECONDS,
            "nbf": current_time - 5,
        }
        token = jwt.encode(payload, self._secret_key, algorithm="HS256", headers=headers)
        logger.info("create a new JWT token。")
        return token

    def _get_auth_header(self) -> dict:
        """
        獲取授權標頭，如果權杖過期或不存在，則自動刷新。
        """
        current_time = int(time.time())
        # 如果權杖不存在或即將過期 (提前 60 秒刷新)，則重新生成
        if not self._token or (current_time - self._token_generated_time) >= (self.TOKEN_EXPIRATION_SECONDS - 60):
            self._token = self._encode_jwt_token()
            self._token_generated_time = current_time
        
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    @staticmethod
    def _image_to_base64(file_path: str) -> str | None:
        """
        將本地圖片檔案轉換為 Base64 編碼的字串。
        這是一個靜態方法，因為它不依賴於類別的任何實例狀態。
        """
        logger.info("Converting image to Base64: %s", file_path)
        try:
            with open(file_path, 'rb') as image_file:
                binary_data = image_file.read()
                base64_bytes = base64.b64encode(binary_data)
                image_str = base64_bytes.decode('utf-8')
                return image_str
        except FileNotFoundError:
            logger.error("file not found: %s", file_path)
            return None
        except Exception as e:
            logger.error("covert to Base64 is failed:%s", e)
            return None

    def _poll_task_status(self, task_status_url: str) -> dict | None:
        """
        輪詢任務狀態直到完成、失敗或超時。
        """
        
        if not task_status_url:
            logger.error("Task status URL is None or empty.")
            return None
        task_id = task_status_url.split("/")[-1]
        start_time = time.time()
        logger.info("Start polling task status for task_id: %s at %s", task_id, task_status_url)
        while time.time() - start_time < self.POLL_TIMEOUT_SECONDS:
            try:
                headers = self._get_auth_header()
                response = requests.get(task_status_url, headers = headers)
                response.raise_for_status()
                
                status_data = response.json()
                logger.info("Received status data for task %s: %s", task_id, status_data)
                task_status = status_data.get('data', {}).get('task_status')

                if task_status == 'succeed':
                    logger.info("Tryon task %s is finish", task_id)
                    return status_data
                elif task_status == 'failed':
                    logger.error("Tryon task %s is finish", task_id)
                    return None
                else:
                    logger.info("Tryon task %s's status is %s", task_id, task_status)
                    time.sleep(self.POLL_INTERVAL_SECONDS)

            except requests.exceptions.HTTPError as e:
                logger.error("Try on is failed %s", e)
                return None
            except Exception as e:
                logger.error("Try on is failed %s", e)
                return None
        
        logger.error("Try on task_id = %s is over time", task_id)
        return None

    def post_try_on_task(self, human_image_url: str, clothes_image_url: str, category = None) -> TryOnInfo | None:
        """
        發起一個虛擬試衣任務。

        Args:
            human_image_b64 (str): 人物模型圖片的 Base64 編碼。
            cloth_image_b64 (str): 服裝圖片的 Base64 編碼。
            category (str): 服裝類別 ('top', 'dress', 'bottom')。

        Returns:
            str | None: 成功時回傳查詢任務URL，失敗則回傳 None。
        """
        logger.info("Try on for person:%s with clothes%s", human_image_url, clothes_image_url)
        if not os.path.exists(human_image_url):
            logger.error("human_image_url does not exist: %s", human_image_url)
        if not os.path.exists(clothes_image_url):
            logger.error("clothes_image_url does not exist: %s", clothes_image_url) 
        human_image_b64 = self._image_to_base64(human_image_url)
        cloth_image_b64 = self._image_to_base64(clothes_image_url)

        if not human_image_b64 or not cloth_image_b64:
            logger.error("Image conversion is failed. Please check the file paths.")
            return None

        task_data = {
            "model_name": "kolors-virtual-try-on-v1-5",
            "human_image": human_image_b64,
            "cloth_image": cloth_image_b64,
        }
        if category:
            task_data["category"] = category
      
      
        headers = self._get_auth_header()
        try_on_Info = TryOnInfo()  
        try:
            logger.info("post try on task to %s", self.API_BASE_URL)
            response = requests.post(self.API_BASE_URL, headers=headers, json=task_data)
            #response.raise_for_status()
            
            result_data = response.json()
            logger.debug("Response from try on task creation: %s", result_data)
            task_id = result_data.get('data', {}).get('task_id')

            if not task_id:
                logger.error("Creating Try on task is failed %s", result_data)
                try_on_Info.error_message = result_data.get("message", "Failed to create try on task: No task_id in response")
            else:
                logger.info("Try on task created successfully with ID: %s", task_id)
                task_status_url = f"{self.API_BASE_URL}/{task_id}"
                try_on_Info.token = self._token
                try_on_Info.task_id = task_id
                try_on_Info.status_url = task_status_url
                
                
        except requests.exceptions.HTTPError as http_err:
            logger.error("HTTP error occurred while creating try on task: %s", http_err)
            try_on_Info.error_message = f"HTTP error occurred: {http_err}"
        except Exception as e:
            logger.error("An error occurred while creating try on task: %s", e)
            try_on_Info.error_message = f"An error occurred: {e}"
        finally:
            return try_on_Info
            
        

    def execute(self, human_image_url: str, clothes_image_url: str, category: str = None) -> TryOnInfo | None:
        """
        執行一次完整的虛擬試衣流程。

        Args:
            human_image_path (str): 人物模型圖片的路徑。
            cloth_image_path (str): 服裝圖片的路徑。
            category (str): 服裝類別 ('top', 'dress', 'bottom')。

        Returns:
            str | None: 成功時回傳生成圖片的 URL，失敗則回傳 None。
        """
        try:
            try_on_info = self.post_try_on_task(human_image_url, clothes_image_url, category)
            if not try_on_info:
                logger.error("Failed to create try on task for internal issue.")
                return None
            if not try_on_info.status_url:
                return try_on_info
            
            logger.info("Waiting for 5 seconds before polling task status for task_id: %s", try_on_info.task_id)
            time.sleep(5)
            # 開始輪詢任務結果
            final_status = self._poll_task_status(try_on_info.status_url)
            if final_status:
                image_url = final_status['data']['task_result']['images'][0]['url']
                logger.info("Try on task(%s) completed successfully. Image URL: %s", try_on_info.task_id, image_url)
                try_on_info.image_url =  image_url
            else:
                try_on_info.error_message = "Failed to get first try on getting try-on image."
            
        except requests.exceptions.HTTPError as http_err:
            logger.error("HTTP error occurred while creating try on task: %s", http_err)
            try_on_info.error_message = f"HTTP error occurred for getting try-on image: {http_err}"
        except Exception as e:
            logger.error("An error occurred while creating try on task: %s", e)
            try_on_info.error_message = f"An error occurred for getting try-one image: {e}"
        finally:
            return try_on_info

if __name__ == "__main__":
#    access_key = "AeFCB9EfBbYHAdNBTH8eQyKtyQYD8JP8"
#    secret_key = "NMDyRRRYEPg9gMQrDFNL3HDdhPNLpebr"

    access_key="AttDFfeMpkaFpP3e3rbQkH3mBa8PGb8J"
    secret_key="PQg4yLeBENEtMPEd4QY4TyFDp888MTQK"
        
    print("Current working directory:", os.getcwd())
    base_dir = os.path.join(os.getcwd(), "genoutfit_api", "tests", "data")
    human_image_path = os.path.join(base_dir, "person.png")
    cloth_image_path = os.path.join(base_dir, "pants.jpg")

    if not os.path.exists(human_image_path) or not os.path.exists(cloth_image_path):
        print(f"Test images not found: {human_image_path}, {cloth_image_path}")

    try_on_service = VirtualTryOn(access_key=access_key, secret_key=secret_key)
    result = try_on_service.execute(human_image_path, cloth_image_path)

    if result:
        print(f"Result URL: {result}")
    else:
        print("Execute method failed to return a URL.")