"""Điểm khởi chạy ứng dụng FastAPI, cấu hình CORS và đăng ký các router."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.routers.auth import router as auth_router
from app.routers.budgets import router as budgets_router
from app.routers.categories import router as categories_router
from app.routers.debts import router as debts_router
from app.routers.recurring import router as recurring_router
from app.routers.statistics import router as statistics_router
from app.routers.transactions import router as transactions_router
from app.routers.users import router as users_router
from app.routers.wallets import router as wallets_router

app = FastAPI(
    title=settings.APP_NAME,
    description="RESTful API quản lý thu chi cá nhân",
    version=settings.APP_VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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
app.include_router(wallets_router)
app.include_router(budgets_router)
app.include_router(recurring_router)
app.include_router(debts_router)
