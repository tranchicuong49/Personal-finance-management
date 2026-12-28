"""Kiểm thử nhóm Authentication & User Profile (UC-01 -> UC-05, UC-22, UC-23)."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token
from app.models.user import User


def test_health_endpoints(client):
    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.json()["docs"] == "/docs"

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json() == {"status": "ok"}


def test_register_success_and_password_hashed(client, db_session: Session):
    """UC-01 & BR-04: Đăng ký thành công trả 201, chuẩn hóa email chữ thường, mặc định full_name theo username, lưu Argon2 hash."""
    resp = client.post(
        "/auth/register",
        json={
            "username": "  cuong_01  ",
            "email": "Cuong01@Example.COM",
            "password": "Password123",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["username"] == "cuong_01"
    assert body["email"] == "cuong01@example.com"
    assert body["full_name"] == "cuong_01"
    assert "id" in body and "created_at" in body
    assert "password" not in body and "password_hash" not in body

    user_in_db = db_session.scalar(select(User).where(User.username == "cuong_01"))
    assert user_in_db is not None
    assert user_in_db.email == "cuong01@example.com"
    assert user_in_db.full_name == "cuong_01"
    assert user_in_db.password_hash != "Password123"
    assert user_in_db.password_hash.startswith("$argon2")

    # Đăng ký có gửi kèm full_name tùy chỉnh
    resp_custom = client.post(
        "/auth/register",
        json={
            "username": "cuong_02",
            "email": "cuong02@example.com",
            "full_name": "  Trần Chí Cường  ",
            "password": "Password123",
        },
    )
    assert resp_custom.status_code == 201
    assert resp_custom.json()["full_name"] == "Trần Chí Cường"


def test_register_duplicate_username_or_email(client):
    """UC-01 & BR-03: 1 Email duy nhất 1 tài khoản & chặn trùng username/email không phân biệt hoa/thường (409 Conflict)."""
    first = client.post(
        "/auth/register",
        json={
            "username": "dupuser",
            "email": "dup@example.com",
            "password": "Password123",
        },
    )
    assert first.status_code == 201

    dup_username = client.post(
        "/auth/register",
        json={
            "username": "DupUser",
            "email": "other@example.com",
            "password": "Password123",
        },
    )
    assert dup_username.status_code == 409

    dup_email = client.post(
        "/auth/register",
        json={
            "username": "otheruser",
            "email": "DUP@EXAMPLE.COM",
            "password": "Password123",
        },
    )
    assert dup_email.status_code == 409


def test_register_validation_errors(client):
    """UC-01: Dữ liệu sai định dạng trả 422."""
    # Username quá ngắn
    r1 = client.post(
        "/auth/register",
        json={"username": "ab", "email": "a@example.com", "password": "Password123"},
    )
    assert r1.status_code == 422

    # Email sai định dạng
    r2 = client.post(
        "/auth/register",
        json={"username": "validuser", "email": "not-an-email", "password": "Password123"},
    )
    assert r2.status_code == 422

    # Mật khẩu thiếu chữ số
    r3 = client.post(
        "/auth/register",
        json={"username": "validuser", "email": "a@example.com", "password": "OnlyLettersHere"},
    )
    assert r3.status_code == 422


def test_login_by_username_or_email_and_generic_401(client):
    """UC-02: Đăng nhập được bằng cả username lẫn email; sai tài khoản/mật khẩu trả cùng thông báo 401."""
    client.post(
        "/auth/register",
        json={
            "username": "loginuser",
            "email": "login@example.com",
            "password": "Password123",
        },
    )

    by_username = client.post(
        "/auth/login",
        json={"username_or_email": "loginuser", "password": "Password123"},
    )
    assert by_username.status_code == 200
    assert by_username.json()["token_type"] == "bearer"
    assert by_username.json()["access_token"]
    assert "HttpOnly" in by_username.headers.get("set-cookie", "")

    by_email = client.post(
        "/auth/login",
        json={"username_or_email": "LOGIN@EXAMPLE.COM", "password": "Password123"},
    )
    assert by_email.status_code == 200

    wrong_pw = client.post(
        "/auth/login",
        json={"username_or_email": "loginuser", "password": "WrongPassword1"},
    )
    unknown_user = client.post(
        "/auth/login",
        json={"username_or_email": "nobody", "password": "WrongPassword1"},
    )
    assert wrong_pw.status_code == 401
    assert unknown_user.status_code == 401
    assert wrong_pw.json()["detail"] == unknown_user.json()["detail"]


def test_refresh_token_rotation_and_logout(client):
    """UC-03: Refresh token xoay vòng qua HttpOnly cookie và bị thu hồi thật sự khi Logout."""
    client.post(
        "/auth/register",
        json={
            "username": "sessionuser",
            "email": "session@example.com",
            "password": "Password123",
        },
    )
    login_resp = client.post(
        "/auth/login",
        json={"username_or_email": "sessionuser", "password": "Password123"},
    )
    assert login_resp.status_code == 200
    old_refresh = client.cookies.get(
        settings.REFRESH_COOKIE_NAME,
        path=settings.REFRESH_COOKIE_PATH,
    )
    assert old_refresh

    # Xoay vòng refresh token
    refresh_resp = client.post("/auth/refresh")
    assert refresh_resp.status_code == 200
    assert refresh_resp.json()["access_token"]
    new_refresh = client.cookies.get(
        settings.REFRESH_COOKIE_NAME,
        path=settings.REFRESH_COOKIE_PATH,
    )
    assert new_refresh and new_refresh != old_refresh

    # Thử gửi lại refresh token cũ đã bị thu hồi -> 401
    replay_resp = client.post(
        "/auth/refresh",
        headers={"Cookie": f"{settings.REFRESH_COOKIE_NAME}={old_refresh}"},
    )
    assert replay_resp.status_code == 401

    # Logout (UC-03) -> 204 No Content
    logout_resp = client.post("/auth/logout")
    assert logout_resp.status_code == 204
    assert logout_resp.content == b""

    # Refresh lại bằng token trước khi logout -> 401
    after_logout = client.post(
        "/auth/refresh",
        headers={"Cookie": f"{settings.REFRESH_COOKIE_NAME}={new_refresh}"},
    )
    assert after_logout.status_code == 401


def test_get_current_user_and_view_profile(client, make_user_and_headers):
    """UC-04 & UC-22 (BR-02): Lấy thông tin tài khoản hiện tại với JWT hợp lệ / không hợp lệ / hết hạn."""
    user_json, headers = make_user_and_headers("profile01", "profile01@example.com")

    # Không có token -> 401
    assert client.get("/users/me").status_code == 401

    # Token sai -> 401
    assert (
        client.get("/users/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code
        == 401
    )

    # Token hết hạn -> 401
    expired_tok = create_access_token(user_json["id"], expires_delta=timedelta(seconds=-10))
    assert (
        client.get("/users/me", headers={"Authorization": f"Bearer {expired_tok}"}).status_code
        == 401
    )

    # Token hợp lệ -> 200
    me_resp = client.get("/users/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["id"] == user_json["id"]
    assert me_resp.json()["username"] == "profile01"
    assert "password_hash" not in me_resp.json()


def test_change_password_flow(client):
    """UC-05: Đổi mật khẩu thành công, chặn mật khẩu cũ sai/trùng và thu hồi refresh token cũ."""
    client.post(
        "/auth/register",
        json={
            "username": "pwuser",
            "email": "pw@example.com",
            "password": "OldPassword1",
        },
    )
    login_resp = client.post(
        "/auth/login",
        json={"username_or_email": "pwuser", "password": "OldPassword1"},
    )
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}
    saved_refresh = client.cookies.get(
        settings.REFRESH_COOKIE_NAME,
        path=settings.REFRESH_COOKIE_PATH,
    )

    # Mật khẩu hiện tại sai -> 400
    wrong_cur = client.post(
        "/auth/change-password",
        headers=headers,
        json={"current_password": "WrongOldPassword1", "new_password": "NewPassword2"},
    )
    assert wrong_cur.status_code == 400

    # Mật khẩu mới trùng mật khẩu cũ -> 400
    same_pw = client.post(
        "/auth/change-password",
        headers=headers,
        json={"current_password": "OldPassword1", "new_password": "OldPassword1"},
    )
    assert same_pw.status_code == 400

    # Đổi mật khẩu thành công -> 200
    ok_resp = client.post(
        "/auth/change-password",
        headers=headers,
        json={"current_password": "OldPassword1", "new_password": "NewPassword2"},
    )
    assert ok_resp.status_code == 200

    # Refresh token cũ không còn dùng được -> 401
    old_rt_resp = client.post(
        "/auth/refresh",
        headers={"Cookie": f"{settings.REFRESH_COOKIE_NAME}={saved_refresh}"},
    )
    assert old_rt_resp.status_code == 401

    # Đăng nhập mật khẩu cũ thất bại, mật khẩu mới thành công
    assert (
        client.post(
            "/auth/login",
            json={"username_or_email": "pwuser", "password": "OldPassword1"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/auth/login",
            json={"username_or_email": "pwuser", "password": "NewPassword2"},
        ).status_code
        == 200
    )


def test_update_profile_full_name_and_lock_username_email(client, make_user_and_headers):
    """UC-23 (BR-01, BR-19): Cố định cả username & email (gửi lên bị chặn 422), chỉ cho phép cập nhật full_name."""
    _, headers_a = make_user_and_headers("user_a", "a@example.com")

    # BR-19: Cố tình gửi username hoặc email lên PATCH /users/me đều bị chặn 422
    for forbidden_payload in (
        {"username": "user_a_new"},
        {"full_name": "Tên Mới", "username": "user_a_new"},
        {"full_name": "Tên Mới", "email": "new@example.com"},
        {"email": "new@example.com"},
        {},
        {"full_name": "   "},
    ):
        resp = client.patch("/users/me", headers=headers_a, json=forbidden_payload)
        assert resp.status_code == 422, forbidden_payload

    # Đổi full_name hợp lệ -> 200 OK, username và email giữ nguyên cố định
    updated = client.patch(
        "/users/me",
        headers=headers_a,
        json={"full_name": "  Trần Chí Cường  "},
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Trần Chí Cường"
    assert updated.json()["username"] == "user_a"
    assert updated.json()["email"] == "a@example.com"

    me_after = client.get("/users/me", headers=headers_a)
    assert me_after.status_code == 200
    assert me_after.json()["full_name"] == "Trần Chí Cường"
    assert me_after.json()["username"] == "user_a"
