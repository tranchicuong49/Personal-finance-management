"""Kiểm thử nhóm Wallet Management - UC-24: Create Wallet."""

from decimal import Decimal


def test_create_wallet_success_and_defaults_uc24(client, make_user_and_headers):
    """UC-24 (BR-01, BR-02, BR-21, BR-24): Tạo ví với đầy đủ thông tin và với giá trị mặc định."""
    # Guest chưa xác thực -> 401
    assert (
        client.post(
            "/wallets",
            json={"name": "Tiền mặt", "type": "cash"},
        ).status_code
        == 401
    )

    _, headers = make_user_and_headers("wallet_u1", "wallet1@example.com")

    # 1. Tạo ví với đầy đủ trường (cắt khoảng trắng tên ví, số dư Decimal 2 chữ số thập phân)
    bank_resp = client.post(
        "/wallets",
        headers=headers,
        json={
            "name": "  Vietcombank Chính  ",
            "type": "bank",
            "initial_balance": "12500000.50",
            "icon": "  landmark  ",
            "color": "  #4f46e5  ",
        },
    )
    assert bank_resp.status_code == 201
    bank = bank_resp.json()
    assert bank["name"] == "Vietcombank Chính"
    assert bank["type"] == "bank"
    assert Decimal(bank["initial_balance"]) == Decimal("12500000.50")
    assert Decimal(bank["current_balance"]) == Decimal("12500000.50")
    assert bank["icon"] == "landmark"
    assert bank["color"] == "#4f46e5"
    assert bank["is_archived"] is False
    assert "created_at" in bank
    assert "user_id" not in bank

    # 2. Tạo ví chỉ truyền trường bắt buộc (initial_balance mặc định 0.00, chuỗi rỗng icon/color -> None)
    cash_resp = client.post(
        "/wallets",
        headers=headers,
        json={
            "name": "Tiền mặt",
            "type": "cash",
            "icon": "   ",
            "color": "",
        },
    )
    assert cash_resp.status_code == 201
    cash = cash_resp.json()
    assert cash["name"] == "Tiền mặt"
    assert cash["type"] == "cash"
    assert Decimal(cash["initial_balance"]) == Decimal("0.00")
    assert Decimal(cash["current_balance"]) == Decimal("0.00")
    assert cash["icon"] is None
    assert cash["color"] is None
    assert cash["is_archived"] is False


def test_create_wallet_uniqueness_and_validation_uc24(client, make_user_and_headers):
    """UC-24 (BR-01, BR-21, BR-24): Kiểm tra trùng tên ví trong cùng User (409), khác User (201) và dữ liệu lỗi (422)."""
    _, headers_a = make_user_and_headers("wallet_a", "walleta@example.com")
    _, headers_b = make_user_and_headers("wallet_b", "walletb@example.com")

    first = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví MoMo", "type": "ewallet", "initial_balance": "500000"},
    )
    assert first.status_code == 201

    # BR-24: Trùng tên ví trong cùng tài khoản (kể cả khác type hoặc có khoảng trắng thừa) -> 409 Conflict
    dup_same_type = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "  Ví MoMo  ", "type": "ewallet"},
    )
    assert dup_same_type.status_code == 409

    dup_diff_type = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví MoMo", "type": "other"},
    )
    assert dup_diff_type.status_code == 409

    # BR-01 & BR-24: User B được phép tạo ví trùng tên "Ví MoMo" độc lập -> 201 Created
    other_user_ok = client.post(
        "/wallets",
        headers=headers_b,
        json={"name": "Ví MoMo", "type": "ewallet"},
    )
    assert other_user_ok.status_code == 201

    # Kiểm tra các ràng buộc dữ liệu không hợp lệ -> 422 Unprocessable Entity
    invalid_payloads = [
        {"name": "   ", "type": "cash"},
        {"name": "Ví lỗi loại", "type": "crypto"},
        {"name": "Ví âm tiền", "type": "cash", "initial_balance": "-0.01"},
        {"name": "Ví lẻ 3 số", "type": "cash", "initial_balance": "1000.123"},
    ]
    for bad_payload in invalid_payloads:
        resp = client.post("/wallets", headers=headers_a, json=bad_payload)
        assert resp.status_code == 422, bad_payload
