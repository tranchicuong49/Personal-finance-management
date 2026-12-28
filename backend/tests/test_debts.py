"""Kiểm thử nhóm Debt Management - UC-39, UC-40 & UC-41."""

from datetime import date, timedelta
from decimal import Decimal

from app.models.debt import Debt, DebtPayment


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


def test_get_debts_summary_sorting_filters_and_isolation_uc40(
    client,
    db_session,
    make_user_and_headers,
):
    """UC-40 (BR-01, BR-38): Tổng hợp Phải thu / Phải trả / Công nợ ròng trên dư nợ còn lại, sắp xếp ưu tiên quá hạn và lọc đa tiêu chí."""
    # Guest chưa xác thực -> 401
    assert client.get("/debts").status_code == 401

    _, headers_a = make_user_and_headers("getd_a", "getda@example.com")
    _, headers_b = make_user_and_headers("getd_b", "getdb@example.com")

    # 1. Sổ nợ rỗng -> 200 OK, mọi chỉ số bằng 0 / 0.00
    empty_resp = client.get("/debts", headers=headers_a)
    assert empty_resp.status_code == 200
    assert empty_resp.json() == {
        "total": 0,
        "ongoing_count": 0,
        "settled_count": 0,
        "overdue_count": 0,
        "total_receivable": "0.00",
        "total_payable": "0.00",
        "net_debt_position": "0.00",
        "items": [],
    }

    today = date.today()
    ten_days_ago = (today - timedelta(days=10)).isoformat()
    yesterday = (today - timedelta(days=1)).isoformat()
    next_week = (today + timedelta(days=7)).isoformat()

    wallet_a = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "MBBank", "type": "bank", "initial_balance": "20000000.00"},
    ).json()

    # Tạo 4 khoản nợ cho User A:
    # - d_future_borrow: Đi vay 2,000,000, hạn tuần sau (ongoing, chưa quá hạn)
    # - d_overdue_lend: Cho vay 5,000,000 (sẽ giả lập đã thu 1,500,000 -> còn phải thu 3,500,000), hạn hôm qua (QUÁ HẠN!)
    # - d_no_due_lend: Cho vay 1,000,000, không có hạn trả (ongoing)
    # - d_settled_lend: Cho vay 4,000,000 đã tất toán xong (status='settled', không được tính vào total_receivable hay overdue)
    d_future_borrow = client.post(
        "/debts",
        headers=headers_a,
        json={
            "person_name": "Ngân hàng bạn bè",
            "type": "borrow",
            "principal_amount": "2000000.00",
            "wallet_id": wallet_a["id"],
            "start_date": ten_days_ago,
            "due_date": next_week,
            "description": "Vay ngắn hạn",
        },
    ).json()
    d_overdue_lend = client.post(
        "/debts",
        headers=headers_a,
        json={
            "person_name": "Nguyễn Quốc Bảo",
            "type": "lend",
            "principal_amount": "5000000.00",
            "wallet_id": wallet_a["id"],
            "start_date": ten_days_ago,
            "due_date": yesterday,
            "description": "Ứng tiền dự án 50%",
        },
    ).json()
    d_no_due_lend = client.post(
        "/debts",
        headers=headers_a,
        json={
            "person_name": "Lê Thu Hà",
            "type": "lend",
            "principal_amount": "1000000.00",
            "start_date": today.isoformat(),
        },
    ).json()
    d_settled_lend = client.post(
        "/debts",
        headers=headers_a,
        json={
            "person_name": "Phạm Văn Cũ",
            "type": "lend",
            "principal_amount": "4000000.00",
            "start_date": ten_days_ago,
            "due_date": yesterday,
        },
    ).json()

    # Giả lập lịch sử thanh toán trong DB để kiểm chứng công thức tổng hợp remaining_amount:
    # - d_overdue_lend: đã trả 1,500,000 -> còn phải thu 3,500,000 (30.00%)
    # - d_settled_lend: đã trả đủ 4,000,000 và status = 'settled'
    overdue_obj = db_session.get(Debt, d_overdue_lend["id"])
    settled_obj = db_session.get(Debt, d_settled_lend["id"])
    assert overdue_obj is not None and settled_obj is not None
    db_session.add(
        DebtPayment(
            debt_id=overdue_obj.id,
            user_id=overdue_obj.user_id,
            amount=Decimal("1500000.00"),
            payment_date=today,
        )
    )
    db_session.add(
        DebtPayment(
            debt_id=settled_obj.id,
            user_id=settled_obj.user_id,
            amount=Decimal("4000000.00"),
            payment_date=today,
        )
    )
    settled_obj.status = "settled"
    db_session.commit()

    # Tạo khoản nợ nhiễu của User B (không được cộng lẫn sang User A)
    client.post(
        "/debts",
        headers=headers_b,
        json={
            "person_name": "Đối tác riêng User B",
            "type": "lend",
            "principal_amount": "88000000.00",
            "start_date": ten_days_ago,
            "due_date": yesterday,
        },
    )

    # 2. Kiểm tra GET /debts toàn bộ của User A:
    # - total_receivable = 3,500,000 (Bảo) + 1,000,000 (Hà) = 4,500,000.00 (không cộng 4tr đã settled!)
    # - total_payable = 2,000,000.00
    # - net_debt_position = 4,500,000 - 2,000,000 = +2,500,000.00
    # - Thứ tự sắp xếp: Quá hạn (Bảo) -> Hạn tuần sau (borrow) -> Không hạn (Hà) -> Đã tất toán (Cũ)
    all_debts = client.get("/debts", headers=headers_a).json()
    assert all_debts["total"] == 4
    assert all_debts["ongoing_count"] == 3
    assert all_debts["settled_count"] == 1
    assert all_debts["overdue_count"] == 1
    assert Decimal(all_debts["total_receivable"]) == Decimal("4500000.00")
    assert Decimal(all_debts["total_payable"]) == Decimal("2000000.00")
    assert Decimal(all_debts["net_debt_position"]) == Decimal("2500000.00")

    assert [item["id"] for item in all_debts["items"]] == [
        d_overdue_lend["id"],
        d_future_borrow["id"],
        d_no_due_lend["id"],
        d_settled_lend["id"],
    ]
    assert Decimal(all_debts["items"][0]["paid_amount"]) == Decimal("1500000.00")
    assert Decimal(all_debts["items"][0]["remaining_amount"]) == Decimal("3500000.00")
    assert Decimal(all_debts["items"][0]["progress_percentage"]) == Decimal("30.00")

    # 3. Bộ lọc: is_overdue=true chỉ lấy đúng khoản đang ongoing bị quá hạn (loại trừ khoản đã settled dù due_date hôm qua!)
    overdue_only = client.get(
        "/debts",
        headers=headers_a,
        params={"is_overdue": "true"},
    ).json()
    assert overdue_only["total"] == 1
    assert overdue_only["items"][0]["id"] == d_overdue_lend["id"]

    # Bộ lọc tìm kiếm từ khóa tiếng Việt không phân biệt hoa/thường & ký tự % trên person_name / description
    kw_person = client.get(
        "/debts",
        headers=headers_a,
        params={"keyword": "  quốc bảo  "},
    ).json()
    assert kw_person["total"] == 1
    assert kw_person["items"][0]["id"] == d_overdue_lend["id"]

    kw_pct = client.get(
        "/debts",
        headers=headers_a,
        params={"keyword": "50%"},
    ).json()
    assert kw_pct["total"] == 1
    assert kw_pct["items"][0]["id"] == d_overdue_lend["id"]

    # Bộ lọc theo status=settled và wallet_id
    settled_only = client.get(
        "/debts",
        headers=headers_a,
        params={"status": "settled"},
    ).json()
    assert settled_only["total"] == 1
    assert settled_only["items"][0]["id"] == d_settled_lend["id"]

    by_wallet = client.get(
        "/debts",
        headers=headers_a,
        params={"wallet_id": wallet_a["id"]},
    ).json()
    assert by_wallet["total"] == 2


def test_get_debt_detail_payments_history_ordering_and_isolation_uc41(
    client,
    db_session,
    make_user_and_headers,
):
    """UC-41 (BR-01, BR-02, BR-21, BR-38): Xem chi tiết khoản nợ, lịch sử trả góp theo thứ tự thời gian và bảo vệ quyền sở hữu."""
    # Guest chưa xác thực -> 401
    assert client.get("/debts/1").status_code == 401

    _, headers_a = make_user_and_headers("dtl_a", "dtla@example.com")
    _, headers_b = make_user_and_headers("dtl_b", "dtlb@example.com")

    # Khoản nợ không tồn tại -> 404
    assert client.get("/debts/99999", headers=headers_a).status_code == 404

    wallet_cash = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví Tiền mặt", "type": "cash", "initial_balance": "5000000.00"},
    ).json()
    wallet_bank = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví Techcombank", "type": "bank", "initial_balance": "15000000.00"},
    ).json()

    today = date.today()
    twenty_days_ago = today - timedelta(days=20)
    ten_days_ago = today - timedelta(days=10)
    five_days_ago = today - timedelta(days=5)
    yesterday = today - timedelta(days=1)

    # 1. Khoản nợ chưa có đợt thanh toán nào -> payments=[], paid_amount=0.00
    debt_resp = client.post(
        "/debts",
        headers=headers_a,
        json={
            "person_name": "Đặng Minh Khoa",
            "type": "lend",
            "principal_amount": "9000000.00",
            "wallet_id": wallet_bank["id"],
            "start_date": twenty_days_ago.isoformat(),
            "due_date": yesterday.isoformat(),
            "description": "Cho mượn vốn nhập hàng",
        },
    ).json()

    initial_detail = client.get(f"/debts/{debt_resp['id']}", headers=headers_a)
    assert initial_detail.status_code == 200
    d0 = initial_detail.json()
    assert d0["id"] == debt_resp["id"]
    assert d0["payments"] == []
    assert Decimal(d0["paid_amount"]) == Decimal("0.00")
    assert Decimal(d0["remaining_amount"]) == Decimal("9000000.00")
    assert Decimal(d0["progress_percentage"]) == Decimal("0.00")
    assert d0["is_overdue"] is True
    assert "user_id" not in d0

    # 2. Thêm 3 đợt trả góp KHÔNG theo thứ tự ngày (và 2 đợt cùng ngày để test tie-breaker id ASC):
    debt_obj = db_session.get(Debt, debt_resp["id"])
    assert debt_obj is not None
    p_late = DebtPayment(
        debt_id=debt_obj.id,
        user_id=debt_obj.user_id,
        wallet_id=None,
        amount=Decimal("1000000.00"),
        payment_date=five_days_ago,
        note="Đợt 3 trả tiền mặt ngoài ví",
    )
    p_early_1 = DebtPayment(
        debt_id=debt_obj.id,
        user_id=debt_obj.user_id,
        wallet_id=wallet_cash["id"],
        amount=Decimal("1500000.00"),
        payment_date=ten_days_ago,
        note="Đợt 1 sáng",
    )
    p_early_2 = DebtPayment(
        debt_id=debt_obj.id,
        user_id=debt_obj.user_id,
        wallet_id=wallet_bank["id"],
        amount=Decimal("500000.00"),
        payment_date=ten_days_ago,
        note="Đợt 2 chiều cùng ngày",
    )
    db_session.add_all([p_late, p_early_1, p_early_2])
    db_session.commit()

    # Kiểm tra GET /debts/{id} tổng hợp khớp tuyệt đối với 3 đợt thanh toán và sắp xếp đúng (payment_date ASC, id ASC)
    detail_resp = client.get(f"/debts/{debt_resp['id']}", headers=headers_a)
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert Decimal(detail["principal_amount"]) == Decimal("9000000.00")
    assert Decimal(detail["paid_amount"]) == Decimal("3000000.00")
    assert Decimal(detail["remaining_amount"]) == Decimal("6000000.00")
    # 3,000,000 / 9,000,000 * 100 = 33.3333... -> làm tròn ROUND_HALF_UP = 33.33
    assert Decimal(detail["progress_percentage"]) == Decimal("33.33")
    assert len(detail["payments"]) == 3
    assert [p["note"] for p in detail["payments"]] == [
        "Đợt 1 sáng",
        "Đợt 2 chiều cùng ngày",
        "Đợt 3 trả tiền mặt ngoài ví",
    ]
    assert [Decimal(p["amount"]) for p in detail["payments"]] == [
        Decimal("1500000.00"),
        Decimal("500000.00"),
        Decimal("1000000.00"),
    ]
    assert [p["wallet_id"] for p in detail["payments"]] == [
        wallet_cash["id"],
        wallet_bank["id"],
        None,
    ]
    for p in detail["payments"]:
        assert p["debt_id"] == debt_resp["id"]
        assert "user_id" not in p
        assert "created_at" in p

    # 3. BR-01: User B truy cập vào debt_id của User A phải bị chặn với 404 Not Found (không lộ sự tồn tại của ID)
    assert client.get(f"/debts/{debt_resp['id']}", headers=headers_b).status_code == 404
