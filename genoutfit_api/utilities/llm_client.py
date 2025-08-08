from langchain_google_genai import ChatGoogleGenerativeAI
from .config import settings
from .logger_config import logger

# 模組級別的變數，用來儲存單例物件
_llm_instance = None

def get_llm_client():
    """
    獲取 ChatGoogleGenerativeAI 的單例物件。
    
    第一次被呼叫時，會建立一個新的物件。
    後續的呼叫將返回已建立的物件。
    
    Returns:
        ChatGoogleGenerativeAI: LLM 客戶端的單例物件。
    """
    global _llm_instance
    
    if _llm_instance is None:
        logger.info("Initializing LLM client(%s) for the first time...", settings.GEMINI_MODEL)
        try:
            _llm_instance = ChatGoogleGenerativeAI(
                model=settings.GEMINI_MODEL, 
                google_api_key=settings.GEMINI_API_KEY
            )
            logger.info("LLM client initialized successfully.")
        except Exception as e:
            logger.error("Failed to initialize LLM client: %s", e)
            # 如果初始化失敗，可以選擇拋出異常或返回 None
            raise e
            
    return _llm_instance