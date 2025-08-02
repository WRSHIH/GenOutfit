from fastapi import APIRouter
from . import register, login, user_profile # 引入新的 profile 模組

router = APIRouter()

# 包含所有子路由
router.include_router(register.router, tags=["Authentication"])
router.include_router(login.router, tags=["Authentication"])
router.include_router(user_profile.router, tags=["User"]) 