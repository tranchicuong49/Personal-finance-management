"""Kiểm thử nhóm Wallet Management - UC-24 & UC-25."""

from decimal import Decimal

from app.models.wallet import Wallet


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


def test_get_wallets_dynamic_balance_and_archived_uc25(
    client,
    db_session,
    make_user_and_headers,
):
    """UC-25 (BR-01, BR-11, BR-21, BR-25): Danh sách ví, chi tiết ví, số dư động theo giao dịch và loại trừ ví archived khỏi total_balance."""
    # Guest chưa xác thực -> 401
    assert client.get("/wallets").status_code == 401
    assert client.get("/wallets/1").status_code == 401

    _, headers_a = make_user_and_headers("getw_a", "getwa@example.com")
    _, headers_b = make_user_and_headers("getw_b", "getwb@example.com")

    # Tài khoản mới chưa tạo ví -> 200 OK, total_balance = 0.00, items = []
    empty_resp = client.get("/wallets", headers=headers_a)
    assert empty_resp.status_code == 200
    assert empty_resp.json() == {"total_balance": "0.00", "items": []}

    # Tạo 3 ví cho User A: Ngân hàng (10tr), Thẻ tín dụng (0đ), Ví cũ sẽ lưu trữ (2tr)
    w_bank = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Techcombank", "type": "bank", "initial_balance": "10000000.00"},
    ).json()
    w_credit = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Thẻ Visa", "type": "credit", "initial_balance": "0.00"},
    ).json()
    w_old = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví heo đất cũ", "type": "cash", "initial_balance": "2000000.00"},
    ).json()

    # Tạo ví của User B (không được lọt sang User A và User A không được gắn giao dịch vào ví B)
    w_b = client.post(
        "/wallets",
        headers=headers_b,
        json={"name": "Ví riêng User B", "type": "bank", "initial_balance": "99000000.00"},
    ).json()

    cat_salary = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Lương", "type": "income"},
    ).json()
    cat_food = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Ăn uống", "type": "expense"},
    ).json()

    # BR-11: User A tạo giao dịch gắn wallet_id của User B -> 404
    cross_wallet_tx = client.post(
        "/transactions",
        headers=headers_a,
        json={
            "category_id": cat_food["id"],
            "wallet_id": w_b["id"],
            "amount": "50000.00",
            "type": "expense",
            "transaction_date": "2026-12-20",
        },
    )
    assert cross_wallet_tx.status_code == 404

    # Phát sinh giao dịch cho User A:
    # - Techcombank: +15,000,000 (thu) - 3,500,000.50 (chi) => current = 21,499,999.50
    # - Thẻ Visa: -1,200,000.00 (chi) => current = -1,200,000.00 (số dư âm hợp lệ)
    # - 1 giao dịch không chọn ví (wallet_id = None) => không cộng/trừ vào ví nào
    tx_payloads = [
        (cat_salary["id"], w_bank["id"], "15000000.00", "income"),
        (cat_food["id"], w_bank["id"], "3500000.50", "expense"),
        (cat_food["id"], w_credit["id"], "1200000.00", "expense"),
        (cat_food["id"], None, "800000.00", "expense"),
    ]
    created_tx_ids = []
    for cid, wid, amt, ttype in tx_payloads:
        r = client.post(
            "/transactions",
            headers=headers_a,
            json={
                "category_id": cid,
                "wallet_id": wid,
                "amount": amt,
                "type": ttype,
                "transaction_date": "2026-12-21",
            },
        )
        assert r.status_code == 201
        created_tx_ids.append(r.json()["id"])

    # Lọc giao dịch theo wallet_id
    bank_txs = client.get(
        "/transactions",
        headers=headers_a,
        params={"wallet_id": w_bank["id"]},
    )
    assert bank_txs.status_code == 200
    assert bank_txs.json()["total"] == 2

    # Đánh dấu ví w_old là archived trong DB để kiểm thử quy tắc tính tổng tài sản ví đang hoạt động
    old_wallet_obj = db_session.get(Wallet, w_old["id"])
    assert old_wallet_obj is not None
    old_wallet_obj.is_archived = True
    db_session.commit()

    # 1. GET /wallets (mặc định include_archived=True): trả đủ 3 ví, nhưng total_balance chỉ cộng 2 ví active
    # total_balance = 21,499,999.50 + (-1,200,000.00) = 20,299,999.50 (không cộng 2,000,000 của ví archived)
    list_all = client.get("/wallets", headers=headers_a)
    assert list_all.status_code == 200
    body_all = list_all.json()
    assert Decimal(body_all["total_balance"]) == Decimal("20299999.50")
    assert len(body_all["items"]) == 3
    assert Decimal(body_all["items"][0]["current_balance"]) == Decimal("21499999.50")
    assert Decimal(body_all["items"][1]["current_balance"]) == Decimal("-1200000.00")
    assert Decimal(body_all["items"][2]["current_balance"]) == Decimal("2000000.00")
    assert body_all["items"][2]["is_archived"] is True

    # 2. GET /wallets?include_archived=false: ẩn ví đã lưu trữ khỏi items, giữ nguyên total_balance
    list_active = client.get(
        "/wallets",
        headers=headers_a,
        params={"include_archived": "false"},
    )
    assert list_active.status_code == 200
    body_active = list_active.json()
    assert Decimal(body_active["total_balance"]) == Decimal("20299999.50")
    assert [w["id"] for w in body_active["items"]] == [w_bank["id"], w_credit["id"]]

    # 3. GET /wallets/{wallet_id}: chính chủ xem được số dư thực tế; xem ví người khác hoặc không tồn tại -> 404
    detail_bank = client.get(f"/wallets/{w_bank['id']}", headers=headers_a)
    assert detail_bank.status_code == 200
    assert Decimal(detail_bank.json()["current_balance"]) == Decimal("21499999.50")

    assert client.get(f"/wallets/{w_b['id']}", headers=headers_a).status_code == 404
    assert client.get("/wallets/999999", headers=headers_a).status_code == 404

    # 4. Khi xóa hoặc sửa giao dịch gắn ví -> current_balance tự động cập nhật ngay lập tức
    assert client.delete(f"/transactions/{created_tx_ids[2]}", headers=headers_a).status_code == 204
    detail_credit = client.get(f"/wallets/{w_credit['id']}", headers=headers_a)
    assert Decimal(detail_credit.json()["current_balance"]) == Decimal("0.00")
