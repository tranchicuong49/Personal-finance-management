"""Kiểm thử nhóm Debt Management - UC-39 -> UC-44."""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select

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
        json={"name": "Ví A", "type": "cash", "initial_balance": "1000000.00"},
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


def test_update_debt_guards_auto_settlement_wallet_sync_and_isolation_uc42(
    client,
    db_session,
    make_user_and_headers,
):
    """UC-42 (BR-01, BR-25, BR-34, BR-36, BR-37, BR-38): Cập nhật khoản nợ, chặn giảm gốc dưới mức đã trả, tự động đóng/mở settled <-> ongoing và đồng bộ số dư ví."""
    # Guest chưa xác thực -> 401
    assert (
        client.patch("/debts/1", json={"person_name": "Tên mới"}).status_code == 401
    )

    _, headers_a = make_user_and_headers("updd_a", "updda@example.com")
    _, headers_b = make_user_and_headers("updd_b", "upddb@example.com")

    # Khoản nợ không tồn tại -> 404
    assert (
        client.patch(
            "/debts/99999",
            headers=headers_a,
            json={"person_name": "Không tồn tại"},
        ).status_code
        == 404
    )

    wallet_1 = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví BIDV", "type": "bank", "initial_balance": "10000000.00"},
    ).json()
    wallet_2 = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví MoMo", "type": "ewallet", "initial_balance": "5000000.00"},
    ).json()
    wallet_b = client.post(
        "/wallets",
        headers=headers_b,
        json={"name": "Ví User B", "type": "cash", "initial_balance": "5000000.00"},
    ).json()

    today = date.today()
    ten_days_ago = today - timedelta(days=10)
    yesterday = today - timedelta(days=1)

    # Tạo khoản Cho vay (lend) 5,000,000 xuất từ Ví BIDV (Ví BIDV còn 5,000,000), hạn hôm qua (is_overdue=True)
    debt = client.post(
        "/debts",
        headers=headers_a,
        json={
            "person_name": "Hoàng Gia Huy",
            "type": "lend",
            "principal_amount": "5000000.00",
            "wallet_id": wallet_1["id"],
            "start_date": ten_days_ago.isoformat(),
            "due_date": yesterday.isoformat(),
            "description": "Cho mượn đợt đầu",
        },
    ).json()
    debt_id = debt["id"]

    # Giả lập đã trả góp 3,000,000 (không gắn ví thanh toán để kiểm tra độc lập số dư gốc trên ví)
    debt_obj = db_session.get(Debt, debt_id)
    assert debt_obj is not None
    db_session.add(
        DebtPayment(
            debt_id=debt_obj.id,
            user_id=debt_obj.user_id,
            amount=Decimal("3000000.00"),
            payment_date=today,
            note="Đã thanh toán một phần",
        )
    )
    db_session.commit()

    # 1. BR-37: Cố tình giảm principal_amount xuống 2,500,000 (< 3,000,000 đã trả) -> 400 Bad Request
    below_paid = client.patch(
        f"/debts/{debt_id}",
        headers=headers_a,
        json={"principal_amount": "2500000.00"},
    )
    assert below_paid.status_code == 400

    # 2. BR-36 (ongoing -> settled): Giảm principal_amount xuống đúng bằng 3,000,000 đã trả (ví dụ xóa nợ phần còn lại)
    # -> Tự động chuyển status='settled', remaining_amount=0.00, is_overdue=False, và Ví BIDV tăng từ 5tr lên 7tr!
    settle_resp = client.patch(
        f"/debts/{debt_id}",
        headers=headers_a,
        json={"principal_amount": "3000000.00"},
    )
    assert settle_resp.status_code == 200
    settled = settle_resp.json()
    assert settled["status"] == "settled"
    assert Decimal(settled["principal_amount"]) == Decimal("3000000.00")
    assert Decimal(settled["paid_amount"]) == Decimal("3000000.00")
    assert Decimal(settled["remaining_amount"]) == Decimal("0.00")
    assert Decimal(settled["progress_percentage"]) == Decimal("100.00")
    assert settled["is_overdue"] is False
    assert Decimal(
        client.get(f"/wallets/{wallet_1['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("7000000.00")

    # 3. BR-36 (settled -> ongoing) + Chuyển nguồn ví (wallet_1 -> wallet_2) + Gỡ hạn trả (due_date=None):
    # Tăng gốc lên 4,000,000 (> 3,000,000 đã trả) -> tự động mở lại status='ongoing', Ví BIDV hoàn về đủ 10tr, Ví MoMo trừ 4tr còn 1tr!
    reopen_resp = client.patch(
        f"/debts/{debt_id}",
        headers=headers_a,
        json={
            "person_name": "  Hoàng Gia Huy (Mới)  ",
            "principal_amount": "4000000.00",
            "wallet_id": wallet_2["id"],
            "due_date": None,
            "description": "   ",
        },
    )
    assert reopen_resp.status_code == 200
    reopened = reopen_resp.json()
    assert reopened["person_name"] == "Hoàng Gia Huy (Mới)"
    assert reopened["status"] == "ongoing"
    assert Decimal(reopened["remaining_amount"]) == Decimal("1000000.00")
    assert Decimal(reopened["progress_percentage"]) == Decimal("75.00")
    assert reopened["wallet_id"] == wallet_2["id"]
    assert reopened["due_date"] is None
    assert reopened["description"] is None
    assert reopened["is_overdue"] is False

    assert Decimal(
        client.get(f"/wallets/{wallet_1['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("10000000.00")
    assert Decimal(
        client.get(f"/wallets/{wallet_2['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("1000000.00")

    # 4. Gỡ liên kết ví (wallet_id=None) -> Ví MoMo hoàn lại đủ 5,000,000.00
    unlink_resp = client.patch(
        f"/debts/{debt_id}",
        headers=headers_a,
        json={"wallet_id": None},
    )
    assert unlink_resp.status_code == 200
    assert unlink_resp.json()["wallet_id"] is None
    assert Decimal(
        client.get(f"/wallets/{wallet_2['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("5000000.00")

    # 5. BR-34: Cập nhật due_date < start_date -> 400 Bad Request
    assert (
        client.patch(
            f"/debts/{debt_id}",
            headers=headers_a,
            json={"due_date": (ten_days_ago - timedelta(days=2)).isoformat()},
        ).status_code
        == 400
    )

    # 6. BR-01: Gắn ví của User B hoặc User B cố tình PATCH khoản nợ của User A -> 404 Not Found
    assert (
        client.patch(
            f"/debts/{debt_id}",
            headers=headers_a,
            json={"wallet_id": wallet_b["id"]},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/debts/{debt_id}",
            headers=headers_b,
            json={"person_name": "Chiếm quyền"},
        ).status_code
        == 404
    )

    # 7. Kiểm tra ràng buộc Schema PATCH (422): payload rỗng, gán null cho trường bắt buộc, hoặc gửi trường cấm (type/status)
    for bad_patch in (
        {},
        {"person_name": None},
        {"person_name": "   "},
        {"principal_amount": None},
        {"start_date": None},
        {"type": "borrow"},
        {"status": "settled"},
    ):
        resp = client.patch(f"/debts/{debt_id}", headers=headers_a, json=bad_patch)
        assert resp.status_code == 422, bad_patch


def test_record_debt_payment_partial_full_wallet_sync_and_guards_uc43(
    client,
    make_user_and_headers,
):
    """UC-43 (BR-01, BR-16, BR-25, BR-26, BR-35, BR-36, BR-38): Ghi nhận trả nợ nhiều đợt qua các ví khác nhau, chặn trả lố dư nợ, tự động settled và bảo toàn thống kê thu/chi."""
    # Guest chưa xác thực -> 401
    assert (
        client.post(
            "/debts/1/payments",
            json={"amount": "100000.00", "payment_date": "2026-12-28"},
        ).status_code
        == 401
    )

    _, headers_a = make_user_and_headers("payd_a", "payda@example.com")
    _, headers_b = make_user_and_headers("payd_b", "paydb@example.com")

    # Khoản nợ không tồn tại -> 404
    assert (
        client.post(
            "/debts/99999/payments",
            headers=headers_a,
            json={"amount": "100000.00", "payment_date": "2026-12-28"},
        ).status_code
        == 404
    )

    w_cash = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Tiền mặt", "type": "cash", "initial_balance": "5000000.00"},
    ).json()
    w_bank = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Vietcombank", "type": "bank", "initial_balance": "10000000.00"},
    ).json()
    w_salary = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví Lương", "type": "bank", "initial_balance": "3000000.00"},
    ).json()
    w_b = client.post(
        "/wallets",
        headers=headers_b,
        json={"name": "Ví User B", "type": "cash", "initial_balance": "2000000.00"},
    ).json()

    today = date.today()
    ten_days_ago = (today - timedelta(days=10)).isoformat()
    yesterday = (today - timedelta(days=1)).isoformat()

    # --- Kịch bản A: Cho vay (lend) 4,000,000 từ Tiền mặt (còn 1,000,000), quá hạn hôm qua ---
    lend = client.post(
        "/debts",
        headers=headers_a,
        json={
            "person_name": "Vũ Hải Nam",
            "type": "lend",
            "principal_amount": "4000000.00",
            "wallet_id": w_cash["id"],
            "start_date": ten_days_ago,
            "due_date": yesterday,
        },
    ).json()
    lend_id = lend["id"]
    assert lend["is_overdue"] is True

    # 1. Thu nợ Đợt 1: 1,500,000 chuyển khoản về Vietcombank (khác ví xuất tiền ban đầu!)
    p1_resp = client.post(
        f"/debts/{lend_id}/payments",
        headers=headers_a,
        json={
            "amount": "1500000.00",
            "payment_date": yesterday,
            "wallet_id": w_bank["id"],
            "note": "  Thu nợ đợt 1 qua chuyển khoản  ",
        },
    )
    assert p1_resp.status_code == 200
    p1 = p1_resp.json()
    assert p1["status"] == "ongoing"
    assert Decimal(p1["paid_amount"]) == Decimal("1500000.00")
    assert Decimal(p1["remaining_amount"]) == Decimal("2500000.00")
    assert Decimal(p1["progress_percentage"]) == Decimal("37.50")
    assert p1["is_overdue"] is True
    assert len(p1["payments"]) == 1
    assert p1["payments"][0]["note"] == "Thu nợ đợt 1 qua chuyển khoản"
    assert p1["payments"][0]["wallet_id"] == w_bank["id"]

    # Vietcombank tăng từ 10tr lên 11.5tr; Tiền mặt vẫn giữ 1tr
    assert Decimal(
        client.get(f"/wallets/{w_bank['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("11500000.00")
    assert Decimal(
        client.get(f"/wallets/{w_cash['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("1000000.00")

    # 2. BR-35: Trả vượt quá dư nợ còn lại (2,500,000.01 > 2,500,000.00) -> 400 Bad Request
    overpay = client.post(
        f"/debts/{lend_id}/payments",
        headers=headers_a,
        json={
            "amount": "2500000.01",
            "payment_date": today.isoformat(),
            "wallet_id": w_bank["id"],
        },
    )
    assert overpay.status_code == 400

    # 3. Thu nợ Đợt 2: Trả nốt đúng 2,500,000.00 (không gắn ví) -> Tự động settled (BR-36) & tắt cờ quá hạn (BR-38)!
    p2_resp = client.post(
        f"/debts/{lend_id}/payments",
        headers=headers_a,
        json={
            "amount": "2500000.00",
            "payment_date": today.isoformat(),
            "note": "   ",
        },
    )
    assert p2_resp.status_code == 200
    p2 = p2_resp.json()
    assert p2["status"] == "settled"
    assert Decimal(p2["paid_amount"]) == Decimal("4000000.00")
    assert Decimal(p2["remaining_amount"]) == Decimal("0.00")
    assert Decimal(p2["progress_percentage"]) == Decimal("100.00")
    assert p2["is_overdue"] is False
    assert len(p2["payments"]) == 2
    assert p2["payments"][1]["note"] is None
    assert p2["payments"][1]["wallet_id"] is None

    # 4. BR-35: Khoản nợ đã settled không cho phép thanh toán thêm -> 400 Bad Request
    after_settled = client.post(
        f"/debts/{lend_id}/payments",
        headers=headers_a,
        json={"amount": "10000.00", "payment_date": today.isoformat()},
    )
    assert after_settled.status_code == 400

    # --- Kịch bản B: Đi vay (borrow) không gắn ví gốc, trả nợ từ Ví Lương -> trừ Ví Lương & khóa xóa Ví Lương ---
    borrow = client.post(
        "/debts",
        headers=headers_a,
        json={
            "person_name": "Chú Tư",
            "type": "borrow",
            "principal_amount": "2000000.00",
            "start_date": ten_days_ago,
        },
    ).json()
    borrow_id = borrow["id"]

    bp_resp = client.post(
        f"/debts/{borrow_id}/payments",
        headers=headers_a,
        json={
            "amount": "800000.00",
            "payment_date": today.isoformat(),
            "wallet_id": w_salary["id"],
            "note": "Trả bớt đợt 1",
        },
    )
    assert bp_resp.status_code == 200
    assert Decimal(bp_resp.json()["remaining_amount"]) == Decimal("1200000.00")

    # BR-25: Ví Lương 3,000,000 - 800,000 (trả nợ khoản borrow) = 2,200,000.00
    assert Decimal(
        client.get(f"/wallets/{w_salary['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("2200000.00")

    # BR-26: Ví Lương đã tham gia thanh toán nợ (debt_payments) -> không được xóa (409 Conflict)
    assert client.delete(f"/wallets/{w_salary['id']}", headers=headers_a).status_code == 409

    # BR-16: Các đợt thu/trả nợ hoàn toàn tách biệt, không làm sai lệch báo cáo Thu - Chi tiêu dùng
    assert client.get("/statistics/balance", headers=headers_a).json() == {
        "total_income": "0.00",
        "total_expense": "0.00",
        "balance": "0.00",
    }

    # --- Kịch bản C: Cô lập dữ liệu User (BR-01) & Validation (422) ---
    assert (
        client.post(
            f"/debts/{borrow_id}/payments",
            headers=headers_a,
            json={
                "amount": "100000.00",
                "payment_date": today.isoformat(),
                "wallet_id": w_b["id"],
            },
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/debts/{borrow_id}/payments",
            headers=headers_b,
            json={"amount": "100000.00", "payment_date": today.isoformat()},
        ).status_code
        == 404
    )

    for bad_pay in (
        {"amount": "0", "payment_date": today.isoformat()},
        {"amount": "-50000", "payment_date": today.isoformat()},
        {"amount": "100.123", "payment_date": today.isoformat()},
        {"amount": "100000"},
    ):
        r = client.post(
            f"/debts/{borrow_id}/payments",
            headers=headers_a,
            json=bad_pay,
        )
        assert r.status_code == 422, bad_pay


def test_delete_debt_cascade_payments_restore_wallets_and_isolation_uc44(
    client,
    db_session,
    make_user_and_headers,
):
    """UC-44 (BR-01, BR-20, BR-25, BR-26): Xóa khoản nợ tự động xóa CASCADE các đợt trả góp con, hoàn nguyên số dư các ví và gỡ khóa xóa ví."""
    # Guest chưa xác thực -> 401
    assert client.delete("/debts/1").status_code == 401

    _, headers_a = make_user_and_headers("deld_a", "delda@example.com")
    _, headers_b = make_user_and_headers("deld_b", "deldb@example.com")

    # Khoản nợ không tồn tại -> 404
    assert client.delete("/debts/99999", headers=headers_a).status_code == 404

    w_origin = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví Gốc Cho Vay", "type": "bank", "initial_balance": "10000000.00"},
    ).json()
    w_repay = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví Nhận Trả Góp", "type": "ewallet", "initial_balance": "2000000.00"},
    ).json()

    today = date.today().isoformat()

    # Tạo khoản Cho vay 4,000,000 từ w_origin (w_origin giảm còn 6,000,000)
    debt = client.post(
        "/debts",
        headers=headers_a,
        json={
            "person_name": "Khoản nợ nhập nhầm",
            "type": "lend",
            "principal_amount": "4000000.00",
            "wallet_id": w_origin["id"],
            "start_date": today,
        },
    ).json()
    debt_id = debt["id"]

    # Ghi nhận 2 đợt thu nợ vào w_repay (1,000,000 + 500,000 = 1,500,000 -> w_repay tăng lên 3,500,000)
    for amt in ("1000000.00", "500000.00"):
        r = client.post(
            f"/debts/{debt_id}/payments",
            headers=headers_a,
            json={
                "amount": amt,
                "payment_date": today,
                "wallet_id": w_repay["id"],
            },
        )
        assert r.status_code == 200

    assert Decimal(
        client.get(f"/wallets/{w_origin['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("6000000.00")
    assert Decimal(
        client.get(f"/wallets/{w_repay['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("3500000.00")

    # Khi khoản nợ còn tồn tại, cả 2 ví đều bị khóa không cho xóa (BR-26 -> 409 Conflict)
    assert client.delete(f"/wallets/{w_origin['id']}", headers=headers_a).status_code == 409
    assert client.delete(f"/wallets/{w_repay['id']}", headers=headers_a).status_code == 409

    # 1. BR-01: User B không được phép xóa khoản nợ của User A -> 404 Not Found
    assert client.delete(f"/debts/{debt_id}", headers=headers_b).status_code == 404

    # 2. User A xóa khoản nợ -> 204 No Content
    del_resp = client.delete(f"/debts/{debt_id}", headers=headers_a)
    assert del_resp.status_code == 204
    assert del_resp.content == b""

    # Truy vấn hoặc xóa lại cùng ID -> 404 Not Found
    assert client.get(f"/debts/{debt_id}", headers=headers_a).status_code == 404
    assert client.delete(f"/debts/{debt_id}", headers=headers_a).status_code == 404

    # 3. BR-20 (ON DELETE CASCADE): Toàn bộ 2 bản ghi con trong debt_payments đã bị xóa sạch khỏi Database
    db_session.expire_all()
    remaining_payments = db_session.scalar(
        select(func.count())
        .select_from(DebtPayment)
        .where(DebtPayment.debt_id == debt_id)
    )
    assert remaining_payments == 0

    # 4. BR-25: Số dư của cả ví xuất gốc (w_origin) và ví nhận trả góp (w_repay) tự động hoàn nguyên 100% về số dư ban đầu!
    assert Decimal(
        client.get(f"/wallets/{w_origin['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("10000000.00")
    assert Decimal(
        client.get(f"/wallets/{w_repay['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("2000000.00")

    # 5. Tổng hợp Sổ nợ (UC-40) trở về 0.00 và cả 2 ví đã được giải phóng khóa xóa (BR-26 -> 204 No Content)
    summary = client.get("/debts", headers=headers_a).json()
    assert summary["total"] == 0
    assert Decimal(summary["total_receivable"]) == Decimal("0.00")

    assert client.delete(f"/wallets/{w_origin['id']}", headers=headers_a).status_code == 204
    assert client.delete(f"/wallets/{w_repay['id']}", headers=headers_a).status_code == 204
