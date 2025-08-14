import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from .config import settings

# 建立一個全域的 logger
logger = logging.getLogger("genoutfit_api")
logger.setLevel(settings.LOG_LEVEL)

# 防止重複加入 handler
if not logger.handlers:
    # 建立客製化的 Formatter
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - [%(module)s.%(funcName)s] - %(message)s')

    # 設定輸出到主控台 (Console)
    if settings.LOG_TO_CONSOLE:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    # 設定輸出到檔案，並啟用檔案輪替 (File Rotation)
    log_dir = settings.LOG_FILE_DIR
    if log_dir:
        # 確保日誌目錄存在
        os.makedirs(log_dir, exist_ok=True)
        
        log_file_path = os.path.join(log_dir, settings.LOG_FILE_NAME)
        
        # 使用 RotatingFileHandler 實現基於大小的輪替
        file_handler = RotatingFileHandler(
            log_file_path,
            maxBytes=settings.LOG_FILE_MAX_BYTES,
            backupCount=settings.LOG_FILE_BACKUP_COUNT,
            encoding='utf-8'
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    logger.info("Logger initialized successfully.")