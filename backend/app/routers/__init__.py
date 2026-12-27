from app.routers.auth import router as auth_router
from app.routers.budgets import router as budgets_router
from app.routers.categories import router as categories_router
from app.routers.debts import router as debts_router
from app.routers.recurring import router as recurring_router
from app.routers.statistics import router as statistics_router
from app.routers.transactions import router as transactions_router
from app.routers.users import router as users_router
from app.routers.wallets import router as wallets_router

__all__ = [
    "auth_router",
    "users_router",
    "categories_router",
    "transactions_router",
    "statistics_router",
    "wallets_router",
    "budgets_router",
    "recurring_router",
    "debts_router",
]
