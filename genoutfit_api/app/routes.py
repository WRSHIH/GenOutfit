from fastapi import APIRouter
from app import person_image, register, login, user_profile, logout, change_password
from app import clothe_image
from app import recommendation  # Import the new module

# 這是最上層的 API 路由器
router = APIRouter()

# 建立一個專門給認證用的子路由器
auth_router = APIRouter()
auth_router.include_router(register.router)
auth_router.include_router(login.router)
auth_router.include_router(logout.router)

# 建立一個專門給圖片上傳用的子路由器
images_router = APIRouter()
images_router.include_router(clothe_image.router)
images_router.include_router(person_image.router)

# 建立一個專門給使用者資訊用的子路由器
user_router = APIRouter()
user_router.include_router(user_profile.router)
user_router.include_router(change_password.router)

# 將子路由器包含進來，並加上各自的群組前綴
router.include_router(auth_router, prefix="/auth", tags=["Authentication"])
router.include_router(images_router, prefix="/images", tags=["Images"])
router.include_router(user_router, prefix="/user", tags=["User"])
router.include_router(recommendation.router, prefix="/recommendation", tags=["Recommendation"])  # Add the new router~