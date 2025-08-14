from langchain_google_genai import ChatGoogleGenerativeAI
from .config import settings
from .logger_config import logger

# 模組級別的變數，用來儲存單例物件
_llm_instance = None
_llm_temperature = 0.0  # Default temperature

def get_llm_client(temperature: float = 0.7):
    """
    獲取 ChatGoogleGenerativeAI 的單例物件。
    
    第一次被呼叫時，會建立一個新的物件。
    後續的呼叫將返回已建立的物件。
    
    Args:
        temperature (float, optional): LLM temperature. Defaults to 0.0.
    
    Returns:
        ChatGoogleGenerativeAI: LLM 客戶端的單例物件。
    """
    global _llm_instance
    global _llm_temperature

    if _llm_instance is None or temperature != _llm_temperature:
        logger.info("Initializing LLM client(%s) with temperature %s for the first time...", settings.GEMINI_MODEL, temperature)
        try:
            _llm_instance = ChatGoogleGenerativeAI(model=settings.GEMINI_MODEL, google_api_key=settings.GEMINI_API_KEY, temperature=temperature)
            _llm_temperature = temperature
            logger.info("LLM client initialized successfully.")
        except Exception as e:
            logger.error("Failed to initialize LLM client: %s", e)
            raise
    else:
        logger.info("Returning existing LLM client with temperature %s", _llm_temperature)

    return _llm_instance