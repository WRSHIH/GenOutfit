#FROM python:3.12.11
FROM python:3.12.11-slim-bookworm

# 設定環境變數，防止 Python 寫入 .pyc 檔案，並確保輸出日誌不被緩衝
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# 設定工作目錄
WORKDIR /app

# Update package lists and install any necessary dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    # Add any other missing libraries here, based on the pip error message
    && rm -rf /var/lib/apt/lists/*

# 安裝相依套件
# 首先只複製 requirements.txt 檔案，以利用 Docker 的層快取機制
# 只有當 requirements.txt 變動時，才會重新執行 pip install
COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip==25.1 && pip install --no-cache-dir -r requirements.txt

# 複製整個應用程式的程式碼到工作目錄
# 注意：在 docker-compose-dev.yml 中，這個目錄會被 volume 掛載覆蓋，
# 但在這裡複製是為了讓映像檔本身是完整的、可獨立執行的。
COPY . .

# 複製 entrypoint 腳本並賦予執行權限
COPY target/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# 指定容器啟動時執行的腳本
ENTRYPOINT ["/entrypoint.sh"]

# 預設執行的命令 (會被 entrypoint.sh 呼叫)
# 監聽 0.0.0.0:80，對應 docker-compose.yml 中的 "8000:80"

CMD ["uvicorn", "run:app", "--host", "0.0.0.0", "--port", "80", "--reload", "--workers", "4"]