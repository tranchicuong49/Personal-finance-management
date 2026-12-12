"""Điểm khởi chạy ứng dụng FastAPI và đăng ký các router."""

from fastapi import FastAPI

from app.core.config import settings
from app.routers.auth import router as auth_router
from app.routers.categories import router as categories_router
from app.routers.statistics import router as statistics_router
from app.routers.transactions import router as transactions_router
from app.routers.users import router as users_router

app = FastAPI(
    title=settings.APP_NAME,
    description="RESTful API quản lý thu chi cá nhân",
    version=settings.APP_VERSION,
)


@app.get("/", tags=["Health"])
def root():
    return {
        "message": "Welcome to Personal Finance Management System (PFMS) API",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok"}


# Đăng ký các router
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(categories_router)
app.include_router(transactions_router)
app.include_router(statistics_router)
