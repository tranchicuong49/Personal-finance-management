"""Kiểm thử nhóm Financial Statistics (UC-17 -> UC-21, UC-38)."""

from decimal import Decimal


def test_empty_statistics_return_zero_without_errors(client, make_user_and_headers):
    """BR-17: Khi chưa có giao dịch nào, mọi API thống kê đều trả 0.00 / [] (không lỗi chia cho 0)."""
    _, headers = make_user_and_headers("empty_stat", "emptystat@example.com")

    inc = client.get("/statistics/total-income", headers=headers)
    assert inc.status_code == 200
    assert inc.json() == {"total_income": "0.00"}

    exp = client.get("/statistics/total-expense", headers=headers)
    assert exp.status_code == 200
    assert exp.json() == {"total_expense": "0.00"}

    bal = client.get("/statistics/balance", headers=headers)
    assert bal.status_code == 200
    assert bal.json() == {
        "total_income": "0.00",
        "total_expense": "0.00",
        "balance": "0.00",
    }

    monthly = client.get(
        "/statistics/monthly",
        headers=headers,
        params={"year": 2026, "month": 12},
    )
    assert monthly.status_code == 200
    assert monthly.json() == {
        "year": 2026,
        "month": 12,
        "total_income": "0.00",
        "total_expense": "0.00",
        "balance": "0.00",
    }

    by_cat = client.get(
        "/statistics/by-category",
        headers=headers,
        params={"type": "expense"},
    )
    assert by_cat.status_code == 200
    assert by_cat.json() == {"type": "expense", "total": "0.00", "items": []}

    trend_daily = client.get(
        "/statistics/trend",
        headers=headers,
        params={"granularity": "daily", "year": 2026, "month": 12},
    )
    assert trend_daily.status_code == 200
    td_body = trend_daily.json()
    assert td_body["total_income"] == "0.00"
    assert td_body["total_expense"] == "0.00"
    assert td_body["balance"] == "0.00"
    assert len(td_body["items"]) == 31
    assert td_body["comparison"]["income_change_percentage"] == "0.00"
    assert td_body["comparison"]["expense_change_percentage"] == "0.00"
    assert td_body["comparison"]["balance_change_percentage"] == "0.00"

    trend_monthly = client.get(
        "/statistics/trend",
        headers=headers,
        params={"granularity": "monthly", "year": 2026},
    )
    assert trend_monthly.status_code == 200
    tm_body = trend_monthly.json()
    assert len(tm_body["items"]) == 12
    assert tm_body["comparison"]["current_period"] == "2026"
    assert tm_body["comparison"]["previous_period"] == "2025"
    assert tm_body["comparison"]["income_change_percentage"] == "0.00"


def test_income_expense_balance_monthly_and_category_statistics(client, make_user_and_headers):
    """UC-17 -> UC-21 (BR-15 -> BR-18, BR-21): Tổng thu, tổng chi, số dư âm/dương, tháng nhuận và tỷ trọng danh mục."""
    _, headers_a = make_user_and_headers("stat_a", "stata@example.com")
    _, headers_b = make_user_and_headers("stat_b", "statb@example.com")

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
    cat_move = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Di chuyển", "type": "expense"},
    ).json()
    # Danh mục chưa có giao dịch (không được xuất hiện trong items của UC-21)
    client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Mua sắm", "type": "expense"},
    )

    # Dữ liệu User A: tháng 12/2026 và ngày nhuận 29/02/2024
    tx_list_a = [
        (cat_salary["id"], "15000000.00", "income", "2026-12-05"),
        (cat_food["id"], "5000000.00", "expense", "2026-12-10"),
        (cat_move["id"], "3000000.00", "expense", "2026-12-20"),
        (cat_move["id"], "1000000.00", "expense", "2024-02-29"),
    ]
    for cid, amt, ttype, tdate in tx_list_a:
        assert (
            client.post(
                "/transactions",
                headers=headers_a,
                json={
                    "category_id": cid,
                    "amount": amt,
                    "type": ttype,
                    "transaction_date": tdate,
                },
            ).status_code
            == 201
        )

    # Dữ liệu nhiễu của User B (BR-15: không được cộng lẫn vào User A)
    cat_b = client.post(
        "/categories",
        headers=headers_b,
        json={"name": "Lương B", "type": "income"},
    ).json()
    client.post(
        "/transactions",
        headers=headers_b,
        json={
            "category_id": cat_b["id"],
            "amount": "99000000.00",
            "type": "income",
            "transaction_date": "2026-12-05",
        },
    )

    # UC-17, UC-18, UC-19 trên toàn bộ thời gian (BR-18)
    assert client.get("/statistics/total-income", headers=headers_a).json() == {
        "total_income": "15000000.00"
    }
    assert client.get("/statistics/total-expense", headers=headers_a).json() == {
        "total_expense": "9000000.00"
    }
    assert client.get("/statistics/balance", headers=headers_a).json() == {
        "total_income": "15000000.00",
        "total_expense": "9000000.00",
        "balance": "6000000.00",
    }

    # UC-20: Tháng 02/2024 (năm nhuận 29 ngày) và số dư âm hợp lệ (BR-16)
    feb_leap = client.get(
        "/statistics/monthly",
        headers=headers_a,
        params={"year": 2024, "month": 2},
    )
    assert feb_leap.status_code == 200
    assert feb_leap.json() == {
        "year": 2024,
        "month": 2,
        "total_income": "0.00",
        "total_expense": "1000000.00",
        "balance": "-1000000.00",
    }

    # UC-20: month ngoài 1..12 -> 422
    assert (
        client.get(
            "/statistics/monthly",
            headers=headers_a,
            params={"year": 2026, "month": 13},
        ).status_code
        == 422
    )

    # UC-21: Thống kê chi tiêu theo danh mục trong tháng 12/2026 (5tr = 62.50%, 3tr = 37.50%)
    by_cat = client.get(
        "/statistics/by-category",
        headers=headers_a,
        params={
            "type": "expense",
            "date_from": "2026-12-01",
            "date_to": "2026-12-31",
        },
    )
    assert by_cat.status_code == 200
    data = by_cat.json()
    assert Decimal(data["total"]) == Decimal("8000000.00")
    assert len(data["items"]) == 2
    assert data["items"][0] == {
        "category_id": cat_food["id"],
        "category_name": "Ăn uống",
        "total_amount": "5000000.00",
        "percentage": "62.50",
    }
    assert data["items"][1] == {
        "category_id": cat_move["id"],
        "category_name": "Di chuyển",
        "total_amount": "3000000.00",
        "percentage": "37.50",
    }

    # date_from > date_to -> 400 trên các API hỗ trợ lọc ngày
    for path, extra in (
        ("/statistics/total-income", {}),
        ("/statistics/total-expense", {}),
        ("/statistics/balance", {}),
        ("/statistics/by-category", {"type": "expense"}),
    ):
        bad = client.get(
            path,
            headers=headers_a,
            params={**extra, "date_from": "2026-12-31", "date_to": "2026-12-01"},
        )
        assert bad.status_code == 400


def test_cashflow_trend_daily_monthly_and_comparison_uc38(client, make_user_and_headers):
    """UC-38 (BR-15 -> BR-17, BR-21): Xu hướng theo ngày/tháng, lùi năm tháng 1 -> tháng 12, năm nhuận và % tăng/giảm."""
    # Guest chưa xác thực -> 401
    assert (
        client.get(
            "/statistics/trend",
            params={"granularity": "daily", "year": 2026, "month": 1},
        ).status_code
        == 401
    )

    _, headers_a = make_user_and_headers("trend_a", "trenda@example.com")
    _, headers_b = make_user_and_headers("trend_b", "trendb@example.com")

    # Kiểm tra lỗi tham số: daily nhưng thiếu month -> 400; month hoặc granularity sai -> 422
    assert (
        client.get(
            "/statistics/trend",
            headers=headers_a,
            params={"granularity": "daily", "year": 2026},
        ).status_code
        == 400
    )
    assert (
        client.get(
            "/statistics/trend",
            headers=headers_a,
            params={"granularity": "daily", "year": 2026, "month": 13},
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/statistics/trend",
            headers=headers_a,
            params={"granularity": "weekly", "year": 2026},
        ).status_code
        == 422
    )

    cat_inc = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Lương", "type": "income"},
    ).json()
    cat_exp = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Sinh hoạt", "type": "expense"},
    ).json()
    cat_b = client.post(
        "/categories",
        headers=headers_b,
        json={"name": "Thu nhập B", "type": "income"},
    ).json()

    # Dữ liệu User A:
    # - Tháng 12/2025: Thu 2,000,000 | Chi 4,000,000 | Số dư âm -2,000,000
    # - Tháng 01/2026: Thu 3,000,000 (+50%) | Chi 2,000,000 (-50%) | Số dư +1,000,000 (+150% so với -2tr)
    # - Tháng 02/2024 (nhuận 29 ngày): Thu 500,000 vào ngày 29/02/2024 (tháng 01/2024 trống -> % thu là None)
    tx_samples_a = [
        (cat_inc["id"], "2000000.00", "income", "2025-12-10"),
        (cat_exp["id"], "4000000.00", "expense", "2025-12-20"),
        (cat_inc["id"], "1000000.00", "income", "2026-01-05"),
        (cat_inc["id"], "2000000.00", "income", "2026-01-05"),
        (cat_exp["id"], "2000000.00", "expense", "2026-01-18"),
        (cat_inc["id"], "500000.00", "income", "2024-02-29"),
    ]
    for cid, amt, ttype, tdate in tx_samples_a:
        resp = client.post(
            "/transactions",
            headers=headers_a,
            json={
                "category_id": cid,
                "amount": amt,
                "type": ttype,
                "transaction_date": tdate,
            },
        )
        assert resp.status_code == 201

    # Dữ liệu nhiễu của User B cùng tháng 01/2026
    client.post(
        "/transactions",
        headers=headers_b,
        json={
            "category_id": cat_b["id"],
            "amount": "50000000.00",
            "type": "income",
            "transaction_date": "2026-01-05",
        },
    )

    # 1. Kiểm thử daily tháng 01/2026 (lùi kỳ trước về 12/2025, gộp 2 giao dịch cùng ngày 05/01)
    jan_resp = client.get(
        "/statistics/trend",
        headers=headers_a,
        params={"granularity": "daily", "year": 2026, "month": 1},
    )
    assert jan_resp.status_code == 200
    jan = jan_resp.json()
    assert jan["granularity"] == "daily"
    assert jan["year"] == 2026
    assert jan["month"] == 1
    assert Decimal(jan["total_income"]) == Decimal("3000000.00")
    assert Decimal(jan["total_expense"]) == Decimal("2000000.00")
    assert Decimal(jan["balance"]) == Decimal("1000000.00")
    assert len(jan["items"]) == 31

    day_05 = jan["items"][4]
    assert day_05 == {
        "period": "2026-01-05",
        "total_income": "3000000.00",
        "total_expense": "0.00",
        "balance": "3000000.00",
    }
    day_18 = jan["items"][17]
    assert day_18 == {
        "period": "2026-01-18",
        "total_income": "0.00",
        "total_expense": "2000000.00",
        "balance": "-2000000.00",
    }

    comp = jan["comparison"]
    assert comp["current_period"] == "2026-01"
    assert comp["previous_period"] == "2025-12"
    assert Decimal(comp["income_change_amount"]) == Decimal("1000000.00")
    assert Decimal(comp["income_change_percentage"]) == Decimal("50.00")
    assert Decimal(comp["expense_change_amount"]) == Decimal("-2000000.00")
    assert Decimal(comp["expense_change_percentage"]) == Decimal("-50.00")
    assert Decimal(comp["balance_change_amount"]) == Decimal("3000000.00")
    assert Decimal(comp["balance_change_percentage"]) == Decimal("150.00")

    # 2. Kiểm thử tháng nhuận 02/2024 (29 ngày) & kỳ trước 01/2024 bằng 0 -> % = None, không lỗi chia 0
    leap_resp = client.get(
        "/statistics/trend",
        headers=headers_a,
        params={"granularity": "daily", "year": 2024, "month": 2},
    )
    assert leap_resp.status_code == 200
    leap = leap_resp.json()
    assert len(leap["items"]) == 29
    assert leap["items"][-1]["period"] == "2024-02-29"
    assert Decimal(leap["items"][-1]["total_income"]) == Decimal("500000.00")
    assert leap["comparison"]["income_change_percentage"] is None
    assert Decimal(leap["comparison"]["expense_change_percentage"]) == Decimal("0.00")

    # 3. Kiểm thử monthly cả năm 2026 so sánh với năm 2025 (12 điểm từ 2026-01 đến 2026-12)
    year_resp = client.get(
        "/statistics/trend",
        headers=headers_a,
        params={"granularity": "monthly", "year": 2026},
    )
    assert year_resp.status_code == 200
    yr = year_resp.json()
    assert yr["granularity"] == "monthly"
    assert yr["year"] == 2026
    assert yr["month"] is None
    assert len(yr["items"]) == 12
    assert yr["items"][0] == {
        "period": "2026-01",
        "total_income": "3000000.00",
        "total_expense": "2000000.00",
        "balance": "1000000.00",
    }
    assert yr["items"][11] == {
        "period": "2026-12",
        "total_income": "0.00",
        "total_expense": "0.00",
        "balance": "0.00",
    }
    assert yr["comparison"]["current_period"] == "2026"
    assert yr["comparison"]["previous_period"] == "2025"
    assert Decimal(yr["comparison"]["income_change_percentage"]) == Decimal("50.00")
    assert Decimal(yr["comparison"]["expense_change_percentage"]) == Decimal("-50.00")
