"""Kiểm thử nhóm Financial Statistics (UC-17 -> UC-21)."""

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
