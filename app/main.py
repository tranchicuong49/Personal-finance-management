from fastapi import FastAPI

from app.core.config import settings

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


# Các router sẽ được đăng ký tại đây ở các bước tiếp theo:
# app.include_router(auth.router, prefix="/api/v1/auth", tags=["Authentication"])
# app.include_router(users.router, prefix="/api/v1/users", tags=["Users"])
# app.include_router(categories.router, prefix="/api/v1/categories", tags=["Categories"])
# app.include_router(transactions.router, prefix="/api/v1/transactions", tags=["Transactions"])
# app.include_router(statistics.router, prefix="/api/v1/statistics", tags=["Statistics"])
