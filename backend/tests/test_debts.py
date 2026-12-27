"""Kiểm thử nhóm Debt Management - UC-39: Create Debt."""

from datetime import date, timedelta
from decimal import Decimal


def test_create_debt_wallet_sync_overdue_and_stats_isolation_uc39(
    client,
    make_user_and_headers,
):
    """UC-39 (BR-01, BR-02, BR-16, BR-21, BR-25, BR-34, BR-38): Tạo khoản cho vay & đi vay, đồng bộ số dư ví, cờ quá hạn và tách khỏi thống kê thu/chi."""
    # Guest chưa xác thực -> 401
    assert (
        client.post(
            "/debts",
            json={
                "person_name": "Nguyễn Văn A",
                "type": "lend",
                "principal_amount": "1000000.00",
                "start_date": "2026-12-20",
            },
        ).status_code
        == 401
    )

    _, headers = make_user_and_headers("debt_u1", "debt1@example.com")

    wallet_bank = client.post(
        "/wallets",
        headers=headers,
        json={"name": "Vietcombank", "type": "bank", "initial_balance": "10000000.00"},
    ).json()
    wallet_cash = client.post(
        "/wallets",
        headers=headers,
        json={"name": "Tiền mặt", "type": "cash", "initial_balance": "500000.00"},
    ).json()

    today = date.today()
    next_month = (today + timedelta(days=30)).isoformat()
    ten_days_ago = (today - timedelta(days=10)).isoformat()
    yesterday = (today - timedelta(days=1)).isoformat()

    # 1. Khoản Cho vay (lend) 3,000,000 từ Vietcombank, hạn trả tháng sau -> trừ ví còn 7tr, chưa quá hạn
    lend_resp = client.post(
        "/debts",
        headers=headers,
        json={
            "person_name": "  Trần Minh Tuấn  ",
            "type": "lend",
            "principal_amount": "3000000.00",
            "wallet_id": wallet_bank["id"],
            "start_date": today.isoformat(),
            "due_date": next_month,
            "description": "  Cho bạn mượn đóng học phí  ",
        },
    )
    assert lend_resp.status_code == 201
    lend = lend_resp.json()
    assert lend["person_name"] == "Trần Minh Tuấn"
    assert lend["type"] == "lend"
    assert lend["wallet_id"] == wallet_bank["id"]
    assert Decimal(lend["principal_amount"]) == Decimal("3000000.00")
    assert Decimal(lend["paid_amount"]) == Decimal("0.00")
    assert Decimal(lend["remaining_amount"]) == Decimal("3000000.00")
    assert Decimal(lend["progress_percentage"]) == Decimal("0.00")
    assert lend["description"] == "Cho bạn mượn đóng học phí"
    assert lend["status"] == "ongoing"
    assert lend["is_overdue"] is False
    assert "user_id" not in lend

    # 2. Khoản Đi vay (borrow) 2,000,000.50 nhận vào Tiền mặt, hạn trả hôm qua -> cộng ví lên 2,500,000.50, is_overdue=True!
    borrow_resp = client.post(
        "/debts",
        headers=headers,
        json={
            "person_name": "Chị Lan",
            "type": "borrow",
            "principal_amount": "2000000.50",
            "wallet_id": wallet_cash["id"],
            "start_date": ten_days_ago,
            "due_date": yesterday,
            "description": "   ",
        },
    )
    assert borrow_resp.status_code == 201
    borrow = borrow_resp.json()
    assert borrow["type"] == "borrow"
    assert borrow["description"] is None
    assert borrow["is_overdue"] is True

    # 3. Khoản nợ cũ không gắn ví (wallet_id = None, due_date = None) -> không làm đổi số dư ví nào
    unlinked_resp = client.post(
        "/debts",
        headers=headers,
        json={
            "person_name": "Anh Hoàng",
            "type": "lend",
            "principal_amount": "1500000.00",
            "start_date": ten_days_ago,
        },
    )
    assert unlinked_resp.status_code == 201
    assert unlinked_resp.json()["wallet_id"] is None
    assert unlinked_resp.json()["is_overdue"] is False

    # Kiểm tra đồng bộ số dư Ví (BR-25):
    # - Vietcombank: 10,000,000 - 3,000,000 (lend) = 7,000,000.00
    # - Tiền mặt: 500,000 + 2,000,000.50 (borrow) = 2,500,000.50
    assert Decimal(
        client.get(f"/wallets/{wallet_bank['id']}", headers=headers).json()[
            "current_balance"
        ]
    ) == Decimal("7000000.00")
    assert Decimal(
        client.get(f"/wallets/{wallet_cash['id']}", headers=headers).json()[
            "current_balance"
        ]
    ) == Decimal("2500000.50")

    # Kiểm tra tách bạch Thống kê Thu - Chi (BR-16): Vay/Cho vay không làm nhiễu báo cáo thu nhập hay chi tiêu!
    assert client.get("/statistics/balance", headers=headers).json() == {
        "total_income": "0.00",
        "total_expense": "0.00",
        "balance": "0.00",
    }


def test_create_debt_validation_isolation_and_wallet_guard_uc39(
    client,
    make_user_and_headers,
):
    """UC-39 (BR-01, BR-26, BR-34): Kiểm tra lỗi hạn trả < ngày vay (400), ví User khác (404), khóa xóa ví (409) và lỗi dữ liệu (422)."""
    _, headers_a = make_user_and_headers("debtr_a", "debtra@example.com")
    _, headers_b = make_user_and_headers("debtr_b", "debtrb@example.com")

    w_a = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví A", "type": "cash"},
    ).json()
    w_b = client.post(
        "/wallets",
        headers=headers_b,
        json={"name": "Ví B", "type": "cash"},
    ).json()

    # 1. BR-34: due_date < start_date -> 400 Bad Request; due_date == start_date -> 201 Created
    bad_due = client.post(
        "/debts",
        headers=headers_a,
        json={
            "person_name": "Người vay 1",
            "type": "lend",
            "principal_amount": "500000.00",
            "start_date": "2026-12-25",
            "due_date": "2026-12-20",
        },
    )
    assert bad_due.status_code == 400

    same_due = client.post(
        "/debts",
        headers=headers_a,
        json={
            "person_name": "Người vay trong ngày",
            "type": "lend",
            "principal_amount": "500000.00",
            "wallet_id": w_a["id"],
            "start_date": "2026-12-25",
            "due_date": "2026-12-25",
        },
    )
    assert same_due.status_code == 201

    # 2. BR-01: Gắn wallet_id của User B hoặc không tồn tại -> 404 Not Found
    assert (
        client.post(
            "/debts",
            headers=headers_a,
            json={
                "person_name": "Người vay 2",
                "type": "lend",
                "principal_amount": "500000.00",
                "wallet_id": w_b["id"],
                "start_date": "2026-12-25",
            },
        ).status_code
        == 404
    )

    # 3. BR-26: Ví w_a đã gắn với khoản nợ không được phép xóa -> 409 Conflict
    assert client.delete(f"/wallets/{w_a['id']}", headers=headers_a).status_code == 409

    # 4. Kiểm tra các payload không hợp lệ -> 422
    invalid_payloads = [
        {
            "person_name": "   ",
            "type": "lend",
            "principal_amount": "500000",
            "start_date": "2026-12-25",
        },
        {
            "person_name": "Sai loại",
            "type": "invest",
            "principal_amount": "500000",
            "start_date": "2026-12-25",
        },
        {
            "person_name": "Tiền bằng 0",
            "type": "borrow",
            "principal_amount": "0",
            "start_date": "2026-12-25",
        },
        {
            "person_name": "Quá chữ số thập phân",
            "type": "borrow",
            "principal_amount": "100.999",
            "start_date": "2026-12-25",
        },
    ]
    for bad in invalid_payloads:
        r = client.post("/debts", headers=headers_a, json=bad)
        assert r.status_code == 422, bad
