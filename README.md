# AI衣櫃 (GenOutfit) 專案說明

## 簡介
AI衣櫃 (GenOutfit) 是一個基於人工智慧的行動應用程式，旨在幫助使用者管理個人衣櫃並提供個性化的服裝搭配建議。透過圖像處理和AI分析，使用者可以獲得虛擬試穿的體驗，並根據場合、天氣和個人喜好獲得推薦。

## 功能
- 使用者帳戶管理（登入/註冊）
- 上傳個人全身照片及單件服裝照片
- 背景移除功能
- 服裝自動標籤（類別、顏色、型式等）
- 基於場合、天氣與星座運勢的服裝推薦
- 生成推薦搭配的自然語言描述
- 2.5D 虛擬試穿呈現

## 技術架構
- **前端**: 使用 Flutter 開發，支援 Android 和 iOS 平台
- **後端**: 基於 Python 的 FastAPI 框架
- **資料庫**: MongoDB 和 Elasticsearch
- **AI 服務**: 使用 rembg 進行背景移除，Gemini 2.5 Pro 提供服裝推薦

## 專案結構
```
genoutfit
├── .env                           # 環境變數設定檔
├── .gitignore                     # Git 忽略規則
├── Makefile                       # 自動化腳本工具
├── README.md                      # 專案說明文件
├── docker/                        # Docker 相關設定
│   ├── ...
├── doc/                          # 專案文件
│   └── SRS.md                     # 軟體需求規格書
├── genoutfit_api/                # 後端 FastAPI API 主程式碼目錄
│   ├── ...
└── genoutfit_app/                # Flutter 前端應用主目錄
    ├── ...
```

## Setup Instructions
    The setup instructions is for Linux. You can install WSL on Microsoft Windows.

1. **Clone the repository:**
    - login your GitHub account
    - entry Setting > Developer settings > Personal access tokens > Tokens (classic)
    - click *Generate new token*
    - set the name of token, expire time
    - click "Generate token* to get a new token, please save it, it only shows one time. You will need it to clone a respository.

    ```
    git clone <repository-url>(https)
    ```
    Notes. switch to your banch of code

2. **Install MiniConda :**
    If you just wana try it without development, you can skip 1t.    
    ```
    make install-miniconda
    ```
3. **Install Docker:**
    If you have docker already or you don't wana using docker, you can skip this step.
    ```
    ./scripts/install-docker.sh
    ```
4. **Create a developing environment:**
    ```
    make dev-init
    ```
5. **Activate the virtual environment:**
    IF you don't develop the appilicaion, please skip it. 
    ```
    conda activate ./.venv
    ```
6. **Check what you can do**
    ```
    make help
    ```

7. **Using Cases**
    - Launch the backend API service for developing APP

        - Eding api keys inside .env_dev if you wanat just try it or develop APP. 
    
            ```
            make dev-up
            ```

        - Coding genoutfit_app

    - Develop APIs
        - Eding api keys inside .env_run_api if you wana to develop REST API(Backend). 

        - Lauch required services 
       
            ```
            make run-api
            ```

        - Stop the genoutfit-api container

            ```
            docker stop genoutfit-api
            ```
            or Stop genoutfit-api by docker desktop

        - Run the genoutfit-api after you chagne the codes of APIs
            
            ```
            makee run-api
            ```



## Usage

1. Once the application is running, you can access the API endpoints on http://localhost:8080/docs. 
2. You can use 'make help' to know other actions in Makefile and how to use them.