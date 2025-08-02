# AI衣櫃 (GenOutfit) MVP 軟體需求規格書

- **API**: Application Programming Interface (應用程式介面)
- **2.5D**: 一種視覺呈現方式，透過疊加 2D 圖像來模擬 3D 效果
- **rembg**: 一個用於圖像背景移除的 Python 函式庫
- **Gemini 2.5 Pro**: Google 的多模態大型語言模型 API
- **MongoDB**: 一個 NoSQL 文件型資料庫
- **Elasticsearch**: 一個分散式搜尋和分析引擎
- **Flutter**: Google 開發的開源 UI 軟體開發套件，用於構建跨平台應用程式
- **UUID**: Universally Unique Identifier (通用唯一識別碼)
- **REST API**: Representational State Transfer Application Programming Interface
- **Blob Storage (本地檔案系統)**: 指在伺服器上用於儲存非結構化資料（如圖片）的檔案系統目錄。

### 1.4 參考資料 (References)
- 《AI衣櫃 (GenOutfit) 產品技術架構建議 (3週 MVP)》- 專案內部文件
- [rembg 函式庫文件](https://github.com/danielgatis/rembg)
- [Google Gemini API 文件](https://ai.google.dev/gemini-api/docs)
- MongoDB 官方文件
- Elasticsearch 官方文件
- Flutter 官方文件

### 1.5 概覽 (Overview)
本文件將首先提供產品的總體描述，包括其視角、功能、使用者特徵和操作環境。接著，將詳細闡述系統的功能性需求，分為圖像分析、2.5D 呈現和服裝推薦邏輯。最後，將定義非功能性需求和介面需求。

---

## 2. 總體描述 (Overall Description)

### 2.1 產品視角 (Product Perspective)
「AI衣櫃 (GenOutfit)」是一個獨立的行動應用程式 (Flutter App)，透過 AI 技術幫助使用者管理個人衣櫃並獲得服裝搭配建議。整合圖像處理、AI 分析與推薦邏輯，提供虛擬試穿體驗。

### 2.2 產品功能 (Product Functions)
- 使用者帳戶管理（登入/註冊）
- 上傳個人全身照片
- 上傳單件服裝照片
- 背景移除（服裝與人像）
- 服裝自動標籤（類別、顏色、型式、材質、場合、季節）
- 基於場合、天氣與星座運勢的服裝推薦
- 生成推薦搭配的自然語言描述
- 2.5D 虛擬試穿呈現

### 2.3 使用者特徵 (User Characteristics)
- **一般使用者**：具備基本手機操作能力，對穿搭有興趣
- **目標用戶**：希望獲得個性化服裝建議或視覺化搭配效果者

### 2.4 操作環境 (Operating Environment)
- 前端：支援 Android 與 iOS (Nice to have) 
- 後端：基於 RESTful API 的 Python 服務
- 資料庫：MongoDB、Elasticsearch
- AI 服務：rembg (背景移除)、Gemini 2.5 Pro
- 儲存系統：本地檔案系統

### 2.5 設計與實作限制 (Design and Implementation Constraints)
- 技術棧限制：Flutter, Python, rembg, Gemini, MongoDB, Elasticsearch
- 每次最多推薦 3 組搭配
- 2.5D 虛擬呈現不追求高精度
- 背景移除與分析須在合理時間內完成

### 2.6 假設與依賴 (Assumptions and Dependencies)
- 使用者圖片品質需達標
- rembg 運行穩定
- Gemini API 可穩定使用
- MongoDB 與 Elasticsearch 可正常存取
- 檔案系統儲存空間充足

---

## 3. 系統功能需求 (System Functional Requirements)

### 3.1 圖像分析與服裝標籤 (User Story 1)
- **功能 ID**: `GenOutfit-F-001`

#### GenOutfit-F-001.1 衣服照片上傳
- 介面支援拍照或從相簿上傳
- 接收前端傳來的圖片

#### GenOutfit-F-001.2 圖像背景移除
- 呼叫 rembg 進行背景移除
- 儲存去背圖片至本地系統

#### GenOutfit-F-001.3 服裝標籤
- 呼叫 Gemini API 進行分析
- 產出類別、型式、材質、場合、季節、顏色等資訊(存放在Elasticsearch)

#### GenOutfit-F-001.4 資料儲存
- MongoDB 儲存個人圖片路徑與 UUID
- Elasticsearch 儲存衣服標籤資料、去背後的圖片路徑(URI)與索引(個人UUID為索引名)

### 3.2 2.5D 個人化呈現 (User Story 2 & 3)
- **功能 ID**: `GenOutfit-F-002`

#### GenOutfit-F-002.1 個人照片上傳
- 上傳個人全身照片
- 儲存圖片檔案(暫存原始檔案)

#### GenOutfit-F-002.2 人體背景移除
- 使用 rembg 去背人像
- 儲存至本地與 MongoDB (記錄檔案位置URI)

#### GenOutfit-F-002.3 虛擬試穿圖像處理
- 前端讀取透明背景圖片
- 疊圖處理實現 2.5D 效果（尺寸與角度可微調）

### 3.3 服裝推薦邏輯 (User Story 3)
- **功能 ID**: `GenOutfit-F-003`

#### GenOutfit-F-003.1 推薦條件輸入
- 使用自然語言輸入搭配需求
- Gemini 分析地點、時間、場合、意圖(如"outfit": 08)，得到的結果只有單純的json

#### GenOutfit-F-003.2 天氣與星座分析
- Gemini 分析地點與詢間時段的天氣預測，包含當地的最高溫與最低溫、下雨率率、天氣短述, 得到的結果只有單純的json
- Gemini 分析九星運勢、幸運色, 得到的結果只有單純的json

#### GenOutfit-F-003.3 服裝篩選與搭配
- 從 Elasticsearch 挑選搭配
- 回傳 3 套內的推薦組合

#### GenOutfit-F-003.4 生成推薦描述
- 將搭配資料送至 Gemini 生成描述
- 回傳自然語言穿搭說明，包含地點、場合、天氣、幸運色、搭配理由

---

## 4. 非功能性需求 (Non-Functional Requirements)

### 4.1 性能
- 圖片處理：單張 ≤ 10 秒
- 推薦回應時間 ≤ 10 秒
- App 流暢無明顯卡頓

### 4.2 安全性
- 登入/註冊驗證
- 使用 HTTPS 傳輸
- 資料存儲權限管理
- API 金鑰安全性（後端儲存）

### 4.3 可用性
- 簡潔 UI
- 明確回饋與錯誤訊息
- 跨平台運作正常

### 4.4 可維護性
- 模組化程式碼
- 使用環境變數配置外部服務
- 適當日誌記錄，使用log時不要採用 f-string(formatted string literals)，須採用格式化運算子(formatting operator) 

### 4.5 可擴展性
- Core Service 可水平擴展
- MongoDB、Elasticsearch 支援擴充
- 儲存系統將遷移至雲端（如 S3/MinIO）

### 4.6 相容性
- 支援 iOS、Android 主流版本
- 支援 JPG、PNG 格式圖片

### 4.7 後端技術
- 採用python FastAPI framework
- User authentication 採用FastAPI Users與Pydantic套件
- 採用物件導向(Object-oriented)實作
- DB的CRUD須採用ORM與DAO的設計
- API的資料接到與回應須採用DTO的設計

---

## 5. 介面需求 (Interface Requirements)

### 5.1 使用者介面 (User Interfaces)
- 登入/註冊頁面
- 主介面（上傳、推薦區）
- 2.5D 試穿預覽區
- 推薦描述顯示區

### 5.2 軟體介面 (Software Interfaces)
- 前後端使用 RESTful API (JSON)
- API 端點：
    - GET /api/healty (測試API service是否正常, 無需token)
    - POST /api/auth/register (使用註者冊，無需token)
    - POST /api/auth/login (使用者登入, 無需token, 使用套件FastAPI Users)
    - POST /api/images/clothes (上傳衣服圖片)
    - POST /api/images/person (上傳個人照片)
    - GET /api/recommendations  (獲取服裝推薦，帶有場合/天氣參數)

- 使用 JWT token 驗證（除 /api/healty, /api/auth/register, /api/auth/login）
- Core 與 Gemini：使用 HTTP POST 呼叫
- Core 與 rembg：本地函式呼叫
- Core 與 MongoDB / Elasticsearch：使用 Python 驅動
- **API 文件**：需整合 Swagger 進行測試

### 5.3 通訊介面 (Communications Interfaces)
- 使用 HTTPS 傳輸
- JSON 為主要資料交換格式
- 圖片使用 `multipart/form-data` 或 base64 傳輸

### 6. project file structure

├── .env                           # 環境變數設定檔，用於設定後端的敏感資訊（如API金鑰、資料庫連線等）
├── .gitignore                    # Git 忽略規則，排除不必要提交的檔案與資料夾
├── Makefile                      # 自動化腳本工具，用來定義常用的建構與執行指令
├── README.md                     # 專案總覽與說明文件
|
├── docker/                       #  整合 Docker 開發與部署相關設定的根目錄
│   ├── docker-compose-server.yml     # 主伺服器（整合全部服務）用 docker-compose 設定
│   ├── genoutfit-api/               #  Python FastAPI API 的容器組態
│   │   └── docker-compose-dev.yml      # FastAPI API 開發時使用的 docker-compose 設定
│   ├── nginx/                      #  NGINX 反向代理與 TLS 設定
│   │   ├── Dockerfile                  # NGINX Docker 映像建構檔
│   │   ├── docker-compose-dev.yml     # 開發用 nginx docker-compose 設定
│   │   ├── index.html                 # 測試首頁（可用於檢查 NGINX 是否正常）
│   │   ├── mkcert.sh                  # 自動產生本地 TLS 憑證的工具（使用 mkcert）
│   │   ├── nginx-dev.conf             # NGINX 開發環境組態
│   │   ├── nginx-server.conf          # NGINX 正式伺服器環境組態
│   │   ├── openssl.sh                 # 透過 OpenSSL 建立 TLS 憑證
│   │   ├── sample/                    # NGINX 設定範例樣板
│   │   │   ├── default.conf
│   │   │   └── example.conf
│   │   └── ssl/                       # 本地 TLS 憑證資料夾
│   │       └── certificate.crt
│   ├── elasticsearch/              #  ElasticSearch 服務相關設定
│   │   └── docker-compose-dev.yml     # ElasticSearch 開發環境 docker-compose 設定
│   └── mongodb/                    #  MongoDB 服務相關設定
│       └── docker-compose-dev.yml     # MongoDB 開發環境 docker-compose 設定

├── doc/                           #  專案文件
│   └── SRS.md                         # 軟體需求規格書 Software Requirements Specification（包含功能、限制與使用情境）
├── genoutfit_api/                #  後端 FastAPI API 主程式碼目錄
│   ├── __init__.py                   # 模組初始化
│   ├── app/                          # FastAPI 應用程式邏輯
│   │   ├── __init__.py               # 應用初始化
│   │   ├── routes.py                # 共用 API 路由入口
│   │   ├── register.py              # 註冊 API
│   │   ├── login.py                 # 登入 API
│   │   ├── upload_clothes.py        # 上傳衣服圖片處理邏輯
│   │   ├── upload_person.py         # 上傳人物圖片處理邏輯
│   │   └── recommendations.py       # 生成穿搭推薦結果（Gemini 模型整合）
│   ├── config.py                    # 設定檔：例如資料庫、API 金鑰、模型參數等
│   ├── models/                      # 資料模型（MongoDB、Elasticsearch 結構定義）
│   │   ├── __init__.py              # 模型模組初始化，可擴充其他資料物件
│   ├── run.py                       # API 啟動進入點
│   ├── static/                      # 靜態資源（例如 Swagger 定義、prompt 檔案等）
│   │   ├── swagger.yaml             # 使用 Swagger/OpenAPI 格式定義 API 結構
│   │   └── prompt/                  # Gemini 用的 prompt 模板資料夾
│   ├── target/                      # 部署相關資源
│   │   ├── Dockerfile               # 用於部署 API 的 Dockerfile
│   │   └── entrypoint.sh            # 容器啟動初始化腳本
│   └── tests/                       # 單元測試
│       ├── __init__.py              # 測試初始化模組
│       └── models/                  # 模型測試模組
│           ├── __init__.py
|
├── genoutfit_app/                  # Flutter 前端應用主目錄
│    ├── android/                    # Android 原生設定檔（自動產生）
│    ├── ios/                        # iOS 原生設定檔（自動產生）
│    ├── linux/                      # Linux 桌面平台支援
│    ├── macos/                      # macOS 桌面平台支援
│    ├── web/                        # Web 平台支援
│    ├── windows/                    # Windows 桌面平台支援
│    ├── test/                       # 測試檔案資料夾
│    ├── assets/                     # 靜態資源（圖片、模型等）
│    │   ├── images/                 # 穿搭素材、背景、Icon 圖片等
│    │   └── models/                 # 3D 模型、AI 處理結果、示意圖等
│    └── lib
│        └── main.dart               # Flutter 應用程式的主要入口檔案