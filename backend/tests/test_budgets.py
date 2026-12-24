"""Kiểm thử nhóm Budget Management - UC-29: Create Budget."""

from decimal import Decimal


def test_create_budget_progress_and_alert_thresholds_uc29(
    client,
    make_user_and_headers,
):
    """UC-29 (BR-01, BR-02, BR-21, BR-28, BR-29, BR-30): Tạo ngân sách, tính ngay tiến độ thực chi và 3 mức cảnh báo."""
    # Guest chưa xác thực -> 401
    assert (
        client.post(
            "/budgets",
            json={
                "category_id": 1,
                "year": 2026,
                "month": 12,
                "limit_amount": "3000000.00",
            },
        ).status_code
        == 401
    )

    _, headers = make_user_and_headers("budget_u1", "budget1@example.com")

    cat_food = client.post(
        "/categories",
        headers=headers,
        json={"name": "Ăn uống", "type": "expense"},
    ).json()
    cat_rent = client.post(
        "/categories",
        headers=headers,
        json={"name": "Tiền nhà", "type": "expense"},
    ).json()
    cat_shop = client.post(
        "/categories",
        headers=headers,
        json={"name": "Mua sắm", "type": "expense"},
    ).json()

    # 1. Tạo ngân sách cho danh mục chưa có giao dịch -> spent=0.00, usage=0.00%, alert_status='safe'
    b_food_resp = client.post(
        "/budgets",
        headers=headers,
        json={
            "category_id": cat_food["id"],
            "year": 2026,
            "month": 12,
            "limit_amount": "3000000.00",
        },
    )
    assert b_food_resp.status_code == 201
    b_food = b_food_resp.json()
    assert b_food["category_id"] == cat_food["id"]
    assert b_food["category_name"] == "Ăn uống"
    assert b_food["year"] == 2026
    assert b_food["month"] == 12
    assert Decimal(b_food["limit_amount"]) == Decimal("3000000.00")
    assert Decimal(b_food["spent_amount"]) == Decimal("0.00")
    assert Decimal(b_food["remaining_amount"]) == Decimal("3000000.00")
    assert Decimal(b_food["usage_percentage"]) == Decimal("0.00")
    assert b_food["alert_status"] == "safe"
    assert "user_id" not in b_food

    # 2. Tạo ngân sách giữa tháng khi danh mục đã chi 800,000 / 1,000,000 (đúng ngưỡng 80.00%) -> 'warning'
    # Kèm 1 giao dịch tháng khác (11/2026) để chắc chắn không bị cộng nhầm sang tháng 12/2026
    for amt, tx_date in (("800000.00", "2026-12-10"), ("500000.00", "2026-11-30")):
        assert (
            client.post(
                "/transactions",
                headers=headers,
                json={
                    "category_id": cat_rent["id"],
                    "amount": amt,
                    "type": "expense",
                    "transaction_date": tx_date,
                },
            ).status_code
            == 201
        )

    b_rent = client.post(
        "/budgets",
        headers=headers,
        json={
            "category_id": cat_rent["id"],
            "year": 2026,
            "month": 12,
            "limit_amount": "1000000.00",
        },
    ).json()
    assert Decimal(b_rent["spent_amount"]) == Decimal("800000.00")
    assert Decimal(b_rent["remaining_amount"]) == Decimal("200000.00")
    assert Decimal(b_rent["usage_percentage"]) == Decimal("80.00")
    assert b_rent["alert_status"] == "warning"

    # 3. Danh mục đã chi vượt trần 1,250,000 / 1,000,000 (125.00%) -> 'exceeded', remaining âm
    assert (
        client.post(
            "/transactions",
            headers=headers,
            json={
                "category_id": cat_shop["id"],
                "amount": "1250000.00",
                "type": "expense",
                "transaction_date": "2026-12-20",
            },
        ).status_code
        == 201
    )
    b_shop = client.post(
        "/budgets",
        headers=headers,
        json={
            "category_id": cat_shop["id"],
            "year": 2026,
            "month": 12,
            "limit_amount": "1000000.00",
        },
    ).json()
    assert Decimal(b_shop["spent_amount"]) == Decimal("1250000.00")
    assert Decimal(b_shop["remaining_amount"]) == Decimal("-250000.00")
    assert Decimal(b_shop["usage_percentage"]) == Decimal("125.00")
    assert b_shop["alert_status"] == "exceeded"


def test_create_budget_rules_isolation_and_category_protection_uc29(
    client,
    make_user_and_headers,
):
    """UC-29 (BR-01, BR-08, BR-22, BR-28, BR-29): Chặn danh mục income (400), trùng tháng (409), khác user (404) và bảo vệ danh mục."""
    _, headers_a = make_user_and_headers("brule_a", "brulea@example.com")
    _, headers_b = make_user_and_headers("brule_b", "bruleb@example.com")

    cat_exp_a = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Đi lại", "type": "expense"},
    ).json()
    cat_inc_a = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Lương", "type": "income"},
    ).json()
    cat_exp_b = client.post(
        "/categories",
        headers=headers_b,
        json={"name": "Đi lại B", "type": "expense"},
    ).json()

    # 1. BR-28: Đặt ngân sách cho danh mục thu nhập (income) -> 400 Bad Request
    inc_budget = client.post(
        "/budgets",
        headers=headers_a,
        json={
            "category_id": cat_inc_a["id"],
            "year": 2026,
            "month": 12,
            "limit_amount": "5000000.00",
        },
    )
    assert inc_budget.status_code == 400

    # 2. BR-01: Đặt ngân sách trên danh mục của User B hoặc danh mục không tồn tại -> 404 Not Found
    other_cat_budget = client.post(
        "/budgets",
        headers=headers_a,
        json={
            "category_id": cat_exp_b["id"],
            "year": 2026,
            "month": 12,
            "limit_amount": "1000000.00",
        },
    )
    assert other_cat_budget.status_code == 404

    # 3. BR-29: Tạo ngân sách tháng 12/2026 thành công (201), tạo trùng lại đúng tháng 12/2026 -> 409 Conflict
    first = client.post(
        "/budgets",
        headers=headers_a,
        json={
            "category_id": cat_exp_a["id"],
            "year": 2026,
            "month": 12,
            "limit_amount": "800000.00",
        },
    )
    assert first.status_code == 201

    duplicate = client.post(
        "/budgets",
        headers=headers_a,
        json={
            "category_id": cat_exp_a["id"],
            "year": 2026,
            "month": 12,
            "limit_amount": "900000.00",
        },
    )
    assert duplicate.status_code == 409

    # Cùng danh mục nhưng sang tháng khác (01/2027) -> được phép (201)
    next_month = client.post(
        "/budgets",
        headers=headers_a,
        json={
            "category_id": cat_exp_a["id"],
            "year": 2027,
            "month": 1,
            "limit_amount": "850000.00",
        },
    )
    assert next_month.status_code == 201

    # 4. BR-08 & BR-22: Danh mục đang có ngân sách (dù chưa có giao dịch) vẫn không được xóa (409) hoặc đổi sang income (409)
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
    # Nhưng đổi tên danh mục vẫn hợp lệ (200)
    assert (
        client.patch(
            f"/categories/{cat_exp_a['id']}",
            headers=headers_a,
            json={"name": "Xăng xe & Đi lại"},
        ).status_code
        == 200
    )

    # 5. Lỗi dữ liệu đầu vào -> 422
    invalid_payloads = [
        {"category_id": cat_exp_a["id"], "year": 2026, "month": 0, "limit_amount": "1000"},
        {"category_id": cat_exp_a["id"], "year": 2026, "month": 13, "limit_amount": "1000"},
        {"category_id": cat_exp_a["id"], "year": 1800, "month": 12, "limit_amount": "1000"},
        {"category_id": cat_exp_a["id"], "year": 2026, "month": 12, "limit_amount": "0"},
        {"category_id": cat_exp_a["id"], "year": 2026, "month": 12, "limit_amount": "-500"},
        {"category_id": cat_exp_a["id"], "year": 2026, "month": 12, "limit_amount": "100.999"},
    ]
    for bad in invalid_payloads:
        r = client.post("/budgets", headers=headers_a, json=bad)
        assert r.status_code == 422, bad
