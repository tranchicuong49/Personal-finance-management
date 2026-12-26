"""Kiểm thử nhóm Recurring Transactions - UC-33: Create Recurring Rule."""

from decimal import Decimal


def test_create_recurring_rule_success_and_template_isolation_uc33(
    client,
    make_user_and_headers,
):
    """UC-33 (BR-01, BR-02, BR-11, BR-21, BR-31): Tạo mẫu định kỳ có ví / không ví, vô thời hạn / có end_date và chưa trừ tiền trước khi chạy."""
    # Guest chưa xác thực -> 401
    assert (
        client.post(
            "/recurring",
            json={
                "category_id": 1,
                "amount": "1500000.00",
                "type": "expense",
                "frequency": "monthly",
                "start_date": "2027-01-01",
            },
        ).status_code
        == 401
    )

    _, headers = make_user_and_headers("rec_u1", "rec1@example.com")

    cat_rent = client.post(
        "/categories",
        headers=headers,
        json={"name": "Tiền thuê nhà", "type": "expense"},
    ).json()
    cat_salary = client.post(
        "/categories",
        headers=headers,
        json={"name": "Lương cứng", "type": "income"},
    ).json()
    wallet_bank = client.post(
        "/wallets",
        headers=headers,
        json={"name": "Vietcombank", "type": "bank", "initial_balance": "10000000.00"},
    ).json()

    # 1. Tạo mẫu chi tiêu hằng tháng có gắn ví và ngày kết thúc
    exp_resp = client.post(
        "/recurring",
        headers=headers,
        json={
            "category_id": cat_rent["id"],
            "wallet_id": wallet_bank["id"],
            "amount": "4500000.50",
            "type": "expense",
            "description": "  Tiền phòng trọ đầu tháng  ",
            "frequency": "monthly",
            "start_date": "2027-01-05",
            "end_date": "2027-12-05",
        },
    )
    assert exp_resp.status_code == 201
    exp_rule = exp_resp.json()
    assert exp_rule["category_id"] == cat_rent["id"]
    assert exp_rule["wallet_id"] == wallet_bank["id"]
    assert Decimal(exp_rule["amount"]) == Decimal("4500000.50")
    assert exp_rule["type"] == "expense"
    assert exp_rule["description"] == "Tiền phòng trọ đầu tháng"
    assert exp_rule["frequency"] == "monthly"
    assert exp_rule["start_date"] == "2027-01-05"
    assert exp_rule["end_date"] == "2027-12-05"
    assert exp_rule["next_run_date"] == "2027-01-05"
    assert exp_rule["last_run_date"] is None
    assert exp_rule["is_active"] is True
    assert "user_id" not in exp_rule

    # 2. Tạo mẫu thu nhập hằng tuần vô thời hạn (end_date = None, wallet_id = None, description rỗng -> None)
    inc_resp = client.post(
        "/recurring",
        headers=headers,
        json={
            "category_id": cat_salary["id"],
            "amount": "5000000.00",
            "type": "income",
            "description": "   ",
            "frequency": "weekly",
            "start_date": "2026-12-28",
        },
    )
    assert inc_resp.status_code == 201
    inc_rule = inc_resp.json()
    assert inc_rule["wallet_id"] is None
    assert inc_rule["end_date"] is None
    assert inc_rule["description"] is None
    assert inc_rule["next_run_date"] == "2026-12-28"
    assert inc_rule["is_active"] is True

    # 3. Tạo mẫu định kỳ chỉ lưu cấu hình lịch, chưa được tự ý trừ tiền ví hay cộng vào thống kê trước khi UC-36 chạy
    assert Decimal(
        client.get(f"/wallets/{wallet_bank['id']}", headers=headers).json()["current_balance"]
    ) == Decimal("10000000.00")
    assert client.get("/transactions", headers=headers).json()["total"] == 0


def test_create_recurring_rules_validation_and_fk_protection_uc33(
    client,
    make_user_and_headers,
):
    """UC-33 (BR-01, BR-08, BR-11, BR-22, BR-26, BR-31): Kiểm tra lỗi ngày, lệch loại, chéo user và khóa bảo vệ Category/Wallet."""
    _, headers_a = make_user_and_headers("rec_a", "reca@example.com")
    _, headers_b = make_user_and_headers("rec_b", "recb@example.com")

    cat_exp_a = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Internet", "type": "expense"},
    ).json()
    cat_exp_b = client.post(
        "/categories",
        headers=headers_b,
        json={"name": "Internet B", "type": "expense"},
    ).json()
    wallet_a = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "MoMo A", "type": "ewallet"},
    ).json()
    wallet_b = client.post(
        "/wallets",
        headers=headers_b,
        json={"name": "MoMo B", "type": "ewallet"},
    ).json()

    # 1. BR-31: end_date < start_date -> 400 Bad Request; end_date == start_date -> 201 Created
    bad_dates = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_exp_a["id"],
            "amount": "250000.00",
            "type": "expense",
            "frequency": "monthly",
            "start_date": "2027-06-01",
            "end_date": "2027-05-01",
        },
    )
    assert bad_dates.status_code == 400

    same_dates = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_exp_a["id"],
            "wallet_id": wallet_a["id"],
            "amount": "250000.00",
            "type": "expense",
            "frequency": "daily",
            "start_date": "2027-06-01",
            "end_date": "2027-06-01",
        },
    )
    assert same_dates.status_code == 201

    # 2. BR-11: Loại mẫu định kỳ không khớp loại danh mục -> 400 Bad Request
    mismatch = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_exp_a["id"],
            "amount": "250000.00",
            "type": "income",
            "frequency": "monthly",
            "start_date": "2027-01-01",
        },
    )
    assert mismatch.status_code == 400

    # 3. BR-01 & BR-11: Dùng danh mục hoặc ví của User B -> 404 Not Found
    assert (
        client.post(
            "/recurring",
            headers=headers_a,
            json={
                "category_id": cat_exp_b["id"],
                "amount": "250000.00",
                "type": "expense",
                "frequency": "monthly",
                "start_date": "2027-01-01",
            },
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/recurring",
            headers=headers_a,
            json={
                "category_id": cat_exp_a["id"],
                "wallet_id": wallet_b["id"],
                "amount": "250000.00",
                "type": "expense",
                "frequency": "monthly",
                "start_date": "2027-01-01",
            },
        ).status_code
        == 404
    )

    # 4. BR-08, BR-22 & BR-26: Danh mục và Ví đang được mẫu định kỳ tham chiếu không được xóa (409) hoặc đổi loại (409)
    assert (
        client.delete(f"/categories/{cat_exp_a['id']}", headers=headers_a).status_code
        == 409
    )
    assert (
        client.patch(
            f"/categories/{cat_exp_a['id']}",
            headers=headers_a,
            json={"type": "income"},
        ).status_code
        == 409
    )
    assert (
        client.delete(f"/wallets/{wallet_a['id']}", headers=headers_a).status_code
        == 409
    )

    # 5. Lỗi định dạng dữ liệu đầu vào -> 422
    invalid_payloads = [
        {
            "category_id": cat_exp_a["id"],
            "amount": "0",
            "type": "expense",
            "frequency": "monthly",
            "start_date": "2027-01-01",
        },
        {
            "category_id": cat_exp_a["id"],
            "amount": "100000.123",
            "type": "expense",
            "frequency": "monthly",
            "start_date": "2027-01-01",
        },
        {
            "category_id": cat_exp_a["id"],
            "amount": "100000",
            "type": "expense",
            "frequency": "quarterly",
            "start_date": "2027-01-01",
        },
    ]
    for bad in invalid_payloads:
        r = client.post("/recurring", headers=headers_a, json=bad)
        assert r.status_code == 422, bad
