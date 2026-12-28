"""Cấu hình fixture dùng chung cho bộ kiểm thử Pytest + HTTPX của LYM."""

import asyncio
from collections.abc import Callable, Generator
import os
from typing import Any

import httpx
import pytest
from sqlalchemy import create_engine, delete, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Đảm bảo biến môi trường có giá trị an toàn khi chạy trên CI chưa có file .env
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault(
    "SECRET_KEY",
    "test-only-secret-key-with-at-least-32-bytes-length",
)

from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402
import app.models  # noqa: F401, E402
from app.models.category import Category  # noqa: E402


class SyncASGIClient:
    """Wrapper đồng bộ mỏng quanh httpx.AsyncClient + ASGITransport cho kiểm thử API."""

    def __init__(self, asgi_app: Any, base_url: str = "http://testserver") -> None:
        self._runner = asyncio.Runner()
        self._client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi_app),
            base_url=base_url,
        )
        self._runner.run(self._client.__aenter__())

    @property
    def cookies(self) -> httpx.Cookies:
        return self._client.cookies

    def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        return self._runner.run(self._client.request(method, url, **kwargs))

    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("POST", url, **kwargs)

    def patch(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("PATCH", url, **kwargs)

    def delete(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("DELETE", url, **kwargs)

    def close(self) -> None:
        try:
            self._runner.run(self._client.__aexit__(None, None, None))
        finally:
            self._runner.close()


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Tạo database SQLite in-memory cô lập hoàn toàn cho từng test case."""
    test_db_url = os.environ.get("TEST_DATABASE_URL", "sqlite://")
    if test_db_url.startswith("sqlite"):
        engine = create_engine(
            test_db_url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection: Any, _: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
            # Hỗ trợ lower() Unicode tiếng Việt trên SQLite tương đương PostgreSQL ILIKE
            dbapi_connection.create_function(
                "lower",
                1,
                lambda val: val.lower() if isinstance(val, str) else val,
            )
    else:
        engine = create_engine(test_db_url)

    Base.metadata.create_all(bind=engine)
    testing_session_local = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )
    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[SyncASGIClient, None, None]:
    """Cung cấp HTTPX ASGI client đã gắn với db_session cô lập của test."""

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    fastapi_app.dependency_overrides[get_db] = _override_get_db
    test_client = SyncASGIClient(fastapi_app)
    try:
        yield test_client
    finally:
        test_client.close()
        fastapi_app.dependency_overrides.clear()


@pytest.fixture()
def make_user_and_headers(
    client: SyncASGIClient,
    db_session: Session,
) -> Callable[..., tuple[dict[str, Any], dict[str, str]]]:
    """Helper tạo nhanh tài khoản mới và trả về (user_json, auth_headers)."""

    def _create(
        username: str = "user01",
        email: str = "user01@example.com",
        password: str = "Password123",
        *,
        keep_default_categories: bool = False,
    ) -> tuple[dict[str, Any], dict[str, str]]:
        reg_resp = client.post(
            "/auth/register",
            json={"username": username, "email": email, "password": password},
        )
        assert reg_resp.status_code == 201, reg_resp.text
        user_json = reg_resp.json()

        if not keep_default_categories:
            db_session.execute(
                delete(Category).where(Category.user_id == user_json["id"])
            )
            db_session.commit()

        login_resp = client.post(
            "/auth/login",
            json={"username_or_email": username, "password": password},
        )
        assert login_resp.status_code == 200, login_resp.text
        token = login_resp.json()["access_token"]
        # Xóa cookie mặc định để các test nhiều user không dùng nhầm cookie của nhau
        client.cookies.clear()
        return user_json, {"Authorization": f"Bearer {token}"}

    return _create
