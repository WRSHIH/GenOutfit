from fastapi import FastAPI
from genoutfit_api.app.routes import router
from fastapi.middleware.cors import CORSMiddleware # 1. 引入 CORSMiddleware

app = FastAPI()

# 2. 定義允許的來源
# 在開發環境中，使用 ["*"] 允許所有來源是最簡單的方式。
# 在生產環境中，您應該將其限制為您的前端應用的實際網域。
# 例如: origins = ["https://your-frontend-domain.com", "http://localhost:3000"]
origins = ["*"]

# 3. 將 CORSMiddleware 加入到您的應用中
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True, # 允許 cookies
    allow_methods=["*"],    # 允許所有 HTTP 方法 (GET, POST, PATCH, etc.)
    allow_headers=["*"],    # 允許所有 HTTP 標頭
)

# 將您的主路由器包含進來
app.include_router(router, prefix="/api")