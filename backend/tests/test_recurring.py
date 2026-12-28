"""Kiểm thử nhóm Recurring Transactions - UC-33 -> UC-36."""

from datetime import date, timedelta
from decimal import Decimal

from app.models.recurring_transaction import RecurringTransaction
from app.models.transaction import Transaction
from app.services.recurring_service import advance_date_by_frequency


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


def test_get_recurring_rules_sorting_filters_and_isolation_uc34(
    client,
    db_session,
    make_user_and_headers,
):
    """UC-34 (BR-01, BR-02): Xem danh sách mẫu định kỳ, sắp xếp ưu tiên đang chạy + sắp đến hạn, bộ lọc và cô lập user."""
    # Guest chưa xác thực -> 401
    assert client.get("/recurring").status_code == 401
    assert client.get("/recurring/1").status_code == 401

    _, headers_a = make_user_and_headers("getr_a", "getra@example.com")
    _, headers_b = make_user_and_headers("getr_b", "getrb@example.com")

    # 1. Tài khoản mới chưa có lịch định kỳ -> 200 OK, các bộ đếm bằng 0
    empty_resp = client.get("/recurring", headers=headers_a)
    assert empty_resp.status_code == 200
    assert empty_resp.json() == {
        "total": 0,
        "active_count": 0,
        "due_count": 0,
        "items": [],
    }

    today = date.today()
    yesterday_iso = (today - timedelta(days=1)).isoformat()
    next_month_iso = (today + timedelta(days=30)).isoformat()
    two_days_ago_iso = (today - timedelta(days=2)).isoformat()

    cat_exp = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Hóa đơn cố định", "type": "expense"},
    ).json()
    cat_inc = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Lương tháng", "type": "income"},
    ).json()
    cat_b = client.post(
        "/categories",
        headers=headers_b,
        json={"name": "Lịch riêng B", "type": "expense"},
    ).json()

    # Tạo 3 mẫu định kỳ cho User A:
    # - r_future: active, chưa đến hạn (today + 30 ngày)
    # - r_due: active, ĐÃ đến hạn (today - 1 ngày)
    # - r_paused: sẽ tạm dừng (is_active = False), dù ngày chạy là today - 2 ngày cũng KHÔNG được tính vào due_count
    r_future = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_inc["id"],
            "amount": "20000000.00",
            "type": "income",
            "description": "Lương tháng tới",
            "frequency": "monthly",
            "start_date": next_month_iso,
        },
    ).json()
    r_due = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_exp["id"],
            "amount": "300000.00",
            "type": "expense",
            "description": "Tiền Internet đến hạn",
            "frequency": "monthly",
            "start_date": yesterday_iso,
        },
    ).json()
    r_paused = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_exp["id"],
            "amount": "99000.00",
            "type": "expense",
            "description": "Gói nhạc đã dừng",
            "frequency": "weekly",
            "start_date": two_days_ago_iso,
        },
    ).json()

    paused_obj = db_session.get(RecurringTransaction, r_paused["id"])
    assert paused_obj is not None
    paused_obj.is_active = False
    db_session.commit()

    # Tạo mẫu nhiễu của User B (đang đến hạn nhưng không được lọt sang User A)
    r_b = client.post(
        "/recurring",
        headers=headers_b,
        json={
            "category_id": cat_b["id"],
            "amount": "500000.00",
            "type": "expense",
            "frequency": "daily",
            "start_date": yesterday_iso,
        },
    ).json()

    # 2. GET /recurring (tất cả của User A):
    # Sắp xếp: r_due (active, sớm nhất) -> r_future (active, muộn hơn) -> r_paused (inactive xuống cuối)
    all_resp = client.get("/recurring", headers=headers_a)
    assert all_resp.status_code == 200
    all_body = all_resp.json()
    assert all_body["total"] == 3
    assert all_body["active_count"] == 2
    assert all_body["due_count"] == 1
    assert [item["id"] for item in all_body["items"]] == [
        r_due["id"],
        r_future["id"],
        r_paused["id"],
    ]

    # 3. Bộ lọc: due_only=true chỉ trả về r_due (lịch đang active và next_run_date <= today)
    due_resp = client.get(
        "/recurring",
        headers=headers_a,
        params={"due_only": "true"},
    ).json()
    assert due_resp["total"] == 1
    assert due_resp["items"][0]["id"] == r_due["id"]

    # Bộ lọc kết hợp: is_active=false, type=expense, frequency=weekly -> chỉ khớp r_paused
    paused_filter = client.get(
        "/recurring",
        headers=headers_a,
        params={"is_active": "false", "type": "expense", "frequency": "weekly"},
    ).json()
    assert paused_filter["total"] == 1
    assert paused_filter["items"][0]["id"] == r_paused["id"]

    # 4. GET /recurring/{id}: chính chủ -> 200; User B hoặc không tồn tại -> 404
    detail_ok = client.get(f"/recurring/{r_due['id']}", headers=headers_a)
    assert detail_ok.status_code == 200
    assert detail_ok.json()["description"] == "Tiền Internet đến hạn"

    assert client.get(f"/recurring/{r_b['id']}", headers=headers_a).status_code == 404
    assert client.get("/recurring/999999", headers=headers_a).status_code == 404


def test_toggle_recurring_rule_fast_forward_and_expiry_uc35(
    client,
    make_user_and_headers,
):
    """UC-35 (BR-01, BR-31): Toggle Tắt/Bật công tắc, tự trượt next_run_date khỏi quá khứ để không trừ bù kỳ nghỉ và chặn bật lịch hết hạn."""
    # Kiểm thử toán học lịch dương trên ngày biên tháng 31 -> 28/2 -> 31/3 và năm nhuận 29/2
    feb_28 = advance_date_by_frequency(date(2026, 1, 31), "monthly", anchor_day=31)
    assert feb_28 == date(2026, 2, 28)
    mar_31 = advance_date_by_frequency(feb_28, "monthly", anchor_day=31)
    assert mar_31 == date(2026, 3, 31)
    non_leap = advance_date_by_frequency(date(2024, 2, 29), "yearly", anchor_day=29)
    assert non_leap == date(2025, 2, 28)

    _, headers_a = make_user_and_headers("tog_a", "toga@example.com")
    _, headers_b = make_user_and_headers("tog_b", "togb@example.com")

    cat_gym = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Thẻ tập Gym", "type": "expense"},
    ).json()

    today = date.today()
    past_start = (today - timedelta(days=45)).isoformat()
    past_end = (today - timedelta(days=5)).isoformat()

    # 1. Tạo lịch tập Gym hằng tuần có start_date từ 45 ngày trước -> ban đầu next_run_date ở quá khứ
    gym_rule = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_gym["id"],
            "amount": "400000.00",
            "type": "expense",
            "description": "Đóng phí Gym",
            "frequency": "weekly",
            "start_date": past_start,
        },
    ).json()

    # Guest chưa xác thực -> 401; User B toggle lịch của User A -> 404
    assert client.post(f"/recurring/{gym_rule['id']}/toggle").status_code == 401
    assert (
        client.post(f"/recurring/{gym_rule['id']}/toggle", headers=headers_b).status_code
        == 404
    )

    # Toggle lần 1: Bật -> Tắt (Tạm dừng)
    paused = client.post(
        f"/recurring/{gym_rule['id']}/toggle",
        headers=headers_a,
    )
    assert paused.status_code == 200
    assert paused.json()["is_active"] is False

    # Khi đang tạm dừng, due_count phải bằng 0 dù next_run_date cũ nằm ở quá khứ
    assert client.get("/recurring", headers=headers_a).json()["due_count"] == 0

    # Toggle lần 2: Tắt -> Bật (Kích hoạt lại): next_run_date tự động tịnh tiến lên >= today (không trừ bù 45 ngày nghỉ!)
    resumed = client.post(
        f"/recurring/{gym_rule['id']}/toggle",
        headers=headers_a,
    )
    assert resumed.status_code == 200
    resumed_body = resumed.json()
    assert resumed_body["is_active"] is True
    resumed_next_date = date.fromisoformat(resumed_body["next_run_date"])
    assert resumed_next_date >= today
    assert resumed_next_date < today + timedelta(days=7)

    # 2. Tạo một lịch có end_date đã qua trong quá khứ -> Tắt rồi cố Bật lại phải bị chặn 400 Bad Request
    expired_rule = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_gym["id"],
            "amount": "150000.00",
            "type": "expense",
            "frequency": "weekly",
            "start_date": past_start,
            "end_date": past_end,
        },
    ).json()
    assert (
        client.post(
            f"/recurring/{expired_rule['id']}/toggle", headers=headers_a
        ).json()["is_active"]
        is False
    )

    reactivate_expired = client.post(
        f"/recurring/{expired_rule['id']}/toggle",
        headers=headers_a,
    )
    assert reactivate_expired.status_code == 400

    # Gia hạn end_date sang năm sau đồng thời bật lại qua PATCH -> 200 OK!
    extend_and_enable = client.patch(
        f"/recurring/{expired_rule['id']}",
        headers=headers_a,
        json={
            "end_date": (today + timedelta(days=90)).isoformat(),
            "is_active": True,
        },
    )
    assert extend_and_enable.status_code == 200
    assert extend_and_enable.json()["is_active"] is True
    assert date.fromisoformat(extend_and_enable.json()["next_run_date"]) >= today


def test_update_and_delete_recurring_rule_preserves_history_uc35(
    client,
    db_session,
    make_user_and_headers,
):
    """UC-35 (BR-01, BR-11, BR-31, BR-33): Cập nhật thông số mẫu định kỳ và xóa mẫu vẫn giữ nguyên giao dịch lịch sử (SET NULL)."""
    _, headers_a = make_user_and_headers("updr_a", "updra@example.com")
    _, headers_b = make_user_and_headers("updr_b", "updrb@example.com")

    cat_exp = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Tiền trọ", "type": "expense"},
    ).json()
    cat_inc = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Tiền cho thuê", "type": "income"},
    ).json()
    cat_unused = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Gói thử nghiệm", "type": "expense"},
    ).json()
    wallet_a = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "TPBank", "type": "bank"},
    ).json()
    wallet_b = client.post(
        "/wallets",
        headers=headers_b,
        json={"name": "Ví User B", "type": "bank"},
    ).json()

    rule = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_exp["id"],
            "wallet_id": wallet_a["id"],
            "amount": "4000000.00",
            "type": "expense",
            "description": "Tiền phòng cũ",
            "frequency": "monthly",
            "start_date": "2026-12-01",
            "end_date": "2027-06-01",
        },
    ).json()

    # 1. Cập nhật tăng tiền, đổi đồng thời category + type sang income, gỡ ví về None và gỡ end_date thành vô thời hạn
    upd_resp = client.patch(
        f"/recurring/{rule['id']}",
        headers=headers_a,
        json={
            "category_id": cat_inc["id"],
            "type": "income",
            "wallet_id": None,
            "amount": "4500000.00",
            "description": "  Cho thuê lại phòng  ",
            "frequency": "yearly",
            "end_date": None,
        },
    )
    assert upd_resp.status_code == 200
    upd = upd_resp.json()
    assert upd["category_id"] == cat_inc["id"]
    assert upd["type"] == "income"
    assert upd["wallet_id"] is None
    assert Decimal(upd["amount"]) == Decimal("4500000.00")
    assert upd["description"] == "Cho thuê lại phòng"
    assert upd["frequency"] == "yearly"
    assert upd["end_date"] is None

    # 2. Kiểm tra lỗi nghiệp vụ khi PATCH: lệch loại category (400), end_date < start_date (400), ví User B (404), body rỗng (422)
    assert (
        client.patch(
            f"/recurring/{rule['id']}",
            headers=headers_a,
            json={"type": "expense"},
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/recurring/{rule['id']}",
            headers=headers_a,
            json={"end_date": "2026-11-01"},
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/recurring/{rule['id']}",
            headers=headers_a,
            json={"wallet_id": wallet_b["id"]},
        ).status_code
        == 404
    )
    assert (
        client.patch(f"/recurring/{rule['id']}", headers=headers_a, json={}).status_code
        == 422
    )
    assert (
        client.patch(
            f"/recurring/{rule['id']}", headers=headers_b, json={"amount": "1000"}
        ).status_code
        == 404
    )

    # 3. BR-33: Giả lập 1 giao dịch lịch sử đã từng được sinh từ rule này (gắn recurring_id = rule['id'])
    tx_resp = client.post(
        "/transactions",
        headers=headers_a,
        json={
            "category_id": cat_inc["id"],
            "amount": "4500000.00",
            "type": "income",
            "description": "Kỳ thu đầu tiên",
            "transaction_date": "2026-12-01",
        },
    ).json()
    tx_obj = db_session.get(Transaction, tx_resp["id"])
    assert tx_obj is not None
    tx_obj.recurring_id = rule["id"]
    db_session.commit()

    assert (
        client.get(f"/transactions/{tx_resp['id']}", headers=headers_a).json()[
            "recurring_id"
        ]
        == rule["id"]
    )

    # User B xóa -> 404; User A xóa mẫu định kỳ -> 204 No Content
    assert client.delete(f"/recurring/{rule['id']}", headers=headers_b).status_code == 404
    del_resp = client.delete(f"/recurring/{rule['id']}", headers=headers_a)
    assert del_resp.status_code == 204
    assert client.get(f"/recurring/{rule['id']}", headers=headers_a).status_code == 404

    # Giao dịch lịch sử VẪN CÒN NGUYÊN VẸN và recurring_id tự động chuyển về None (ON DELETE SET NULL)!
    preserved_tx = client.get(f"/transactions/{tx_resp['id']}", headers=headers_a)
    assert preserved_tx.status_code == 200
    assert Decimal(preserved_tx.json()["amount"]) == Decimal("4500000.00")
    assert preserved_tx.json()["recurring_id"] is None

    # 4. Xóa mẫu định kỳ trên danh mục rỗng cũng giải phóng luôn khóa xóa cho danh mục đó
    temp_rule = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_unused["id"],
            "amount": "50000.00",
            "type": "expense",
            "frequency": "monthly",
            "start_date": "2027-01-01",
        },
    ).json()
    assert (
        client.delete(f"/categories/{cat_unused['id']}", headers=headers_a).status_code
        == 409
    )
    assert (
        client.delete(f"/recurring/{temp_rule['id']}", headers=headers_a).status_code
        == 204
    )
    assert (
        client.delete(f"/categories/{cat_unused['id']}", headers=headers_a).status_code
        == 204
    )


def test_process_due_recurring_catchup_idempotency_and_wallet_sync_uc36(
    client,
    make_user_and_headers,
):
    """UC-36 (BR-01, BR-25, BR-32): Chạy bù nhiều kỳ, tự tắt khi hết end_date, đồng bộ số dư ví/thống kê và gọi lặp lại idempotent."""
    # Guest chưa xác thực -> 401
    assert client.post("/recurring/process").status_code == 401

    _, headers_a = make_user_and_headers("proc_a", "proca@example.com")
    _, headers_b = make_user_and_headers("proc_b", "procb@example.com")

    today = date.today()
    two_weeks_ago = today - timedelta(days=14)
    one_week_ago = today - timedelta(days=7)
    next_week = today + timedelta(days=7)
    yesterday = today - timedelta(days=1)
    tomorrow = today + timedelta(days=1)

    # Chưa có lịch nào đến hạn -> trả 0 toàn bộ
    empty_proc = client.post("/recurring/process", headers=headers_a)
    assert empty_proc.status_code == 200
    assert empty_proc.json() == {
        "processed_date": today.isoformat(),
        "processed_rules_count": 0,
        "generated_transactions_count": 0,
        "deactivated_rules_count": 0,
        "transactions": [],
    }

    cat_save = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Phụ cấp tuần", "type": "income"},
    ).json()
    cat_net = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Thuê bao ngày", "type": "expense"},
    ).json()
    wallet_a = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví Chính A", "type": "bank", "initial_balance": "1000000.00"},
    ).json()

    cat_b = client.post(
        "/categories",
        headers=headers_b,
        json={"name": "Chi tiêu B", "type": "expense"},
    ).json()

    # 1. Mẫu 1 (User A): Thu nhập hằng tuần bắt đầu từ 14 ngày trước, vô thời hạn -> phải chạy bù 3 kỳ (-14d, -7d, today)
    r_weekly = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_save["id"],
            "wallet_id": wallet_a["id"],
            "amount": "500000.00",
            "type": "income",
            "description": "Phụ cấp định kỳ",
            "frequency": "weekly",
            "start_date": two_weeks_ago.isoformat(),
        },
    ).json()

    # 2. Mẫu 2 (User A): Chi tiêu hằng ngày có thời hạn 2 ngày (hôm qua -> hôm nay) -> sinh 2 giao dịch rồi tự tắt is_active=False!
    r_bounded = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_net["id"],
            "wallet_id": wallet_a["id"],
            "amount": "100000.00",
            "type": "expense",
            "description": "Gói 4G ngắn hạn",
            "frequency": "daily",
            "start_date": yesterday.isoformat(),
            "end_date": today.isoformat(),
        },
    ).json()

    # 3. Mẫu 3 (User A): Lịch tương lai (ngày mai) -> KHÔNG được chạy sớm
    r_future = client.post(
        "/recurring",
        headers=headers_a,
        json={
            "category_id": cat_net["id"],
            "amount": "999999.00",
            "type": "expense",
            "frequency": "monthly",
            "start_date": tomorrow.isoformat(),
        },
    ).json()

    # 4. Mẫu 4 (User B): Đã đến hạn từ hôm qua -> User A gọi /recurring/process KHÔNG được đụng vào dữ liệu User B
    client.post(
        "/recurring",
        headers=headers_b,
        json={
            "category_id": cat_b["id"],
            "amount": "300000.00",
            "type": "expense",
            "frequency": "daily",
            "start_date": yesterday.isoformat(),
        },
    )

    # Thực thi lần 1 cho User A
    proc_1 = client.post("/recurring/process", headers=headers_a)
    assert proc_1.status_code == 200
    body_1 = proc_1.json()
    assert body_1["processed_date"] == today.isoformat()
    assert body_1["processed_rules_count"] == 2
    assert body_1["generated_transactions_count"] == 5  # 3 tuần thu + 2 ngày chi
    assert body_1["deactivated_rules_count"] == 1  # r_bounded hết hạn sau kỳ hôm nay
    assert len(body_1["transactions"]) == 5

    # Kiểm tra ngày giao dịch được đóng dấu chính xác theo từng kỳ lịch hẹn (không bị dồn hết vào ngày hôm nay)
    weekly_tx_dates = [
        tx["transaction_date"]
        for tx in body_1["transactions"]
        if tx["recurring_id"] == r_weekly["id"]
    ]
    assert weekly_tx_dates == [
        two_weeks_ago.isoformat(),
        one_week_ago.isoformat(),
        today.isoformat(),
    ]

    # Kiểm tra trạng thái cập nhật trên từng mẫu định kỳ của User A
    updated_weekly = client.get(
        f"/recurring/{r_weekly['id']}", headers=headers_a
    ).json()
    assert updated_weekly["is_active"] is True
    assert updated_weekly["last_run_date"] == today.isoformat()
    assert updated_weekly["next_run_date"] == next_week.isoformat()

    updated_bounded = client.get(
        f"/recurring/{r_bounded['id']}", headers=headers_a
    ).json()
    assert updated_bounded["is_active"] is False
    assert updated_bounded["last_run_date"] == today.isoformat()
    assert updated_bounded["next_run_date"] == tomorrow.isoformat()

    updated_future = client.get(
        f"/recurring/{r_future['id']}", headers=headers_a
    ).json()
    assert updated_future["last_run_date"] is None
    assert updated_future["next_run_date"] == tomorrow.isoformat()

    # Kiểm tra đồng bộ tự động sang Ví & Thống kê:
    # Ví Chính A: khởi tạo 1,000,000 + (3 * 500,000) - (2 * 100,000) = 2,300,000.00
    assert Decimal(
        client.get(f"/wallets/{wallet_a['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("2300000.00")
    assert client.get("/statistics/balance", headers=headers_a).json() == {
        "total_income": "1500000.00",
        "total_expense": "200000.00",
        "balance": "1300000.00",
    }

    # BR-32 (Idempotency): Gọi lại POST /recurring/process lần 2 và lần 3 trong cùng ngày -> KHÔNG sinh trùng!
    for _ in range(2):
        proc_again = client.post("/recurring/process", headers=headers_a)
        assert proc_again.status_code == 200
        assert proc_again.json()["processed_rules_count"] == 0
        assert proc_again.json()["generated_transactions_count"] == 0
        assert proc_again.json()["transactions"] == []

    assert client.get("/transactions", headers=headers_a).json()["total"] == 5
    assert Decimal(
        client.get(f"/wallets/{wallet_a['id']}", headers=headers_a).json()[
            "current_balance"
        ]
    ) == Decimal("2300000.00")

    # BR-01: Lịch đến hạn của User B vẫn còn nguyên chưa bị chạy hộ
    assert client.get("/recurring", headers=headers_b).json()["due_count"] == 1
    assert client.get("/transactions", headers=headers_b).json()["total"] == 0


def test_recurring_lifecycle_status_paused_vs_expired_uc34_uc35(
    client,
    make_user_and_headers,
):
    """UC-34 & UC-35: Phân biệt rạch ròi lịch Đang bật (active), Đến hạn cuối (expired) và Tạm dừng theo mùa (paused)."""
    _, headers = make_user_and_headers("rec_life", "reclife@example.com")
    today = date.today()
    yesterday = today - timedelta(days=1)
    next_month = today + timedelta(days=30)

    cat_swim = client.post(
        "/categories",
        headers=headers,
        json={"name": "Đi bơi mùa hè", "type": "expense"},
    ).json()
    wallet = client.post(
        "/wallets",
        headers=headers,
        json={"name": "Ví MB", "type": "bank", "initial_balance": "5000000.00"},
    ).json()

    # 1. Mẫu đang bật bình thường (active)
    r_active = client.post(
        "/recurring",
        headers=headers,
        json={
            "category_id": cat_swim["id"],
            "wallet_id": wallet["id"],
            "amount": "500000.00",
            "type": "expense",
            "description": "Gửi gia đình",
            "frequency": "monthly",
            "start_date": next_month.isoformat(),
        },
    ).json()

    # 2. Mẫu đi bơi theo mùa không đặt hạn cuối, chủ động bấm dừng (paused)
    r_seasonal = client.post(
        "/recurring",
        headers=headers,
        json={
            "category_id": cat_swim["id"],
            "wallet_id": wallet["id"],
            "amount": "300000.00",
            "type": "expense",
            "description": "Vé bơi mùa hè",
            "frequency": "monthly",
            "start_date": next_month.isoformat(),
        },
    ).json()
    toggled = client.post(f"/recurring/{r_seasonal['id']}/toggle", headers=headers)
    assert toggled.status_code == 200
    assert toggled.json()["is_active"] is False

    # 3. Mẫu biết trước hạn cuối (yesterday -> today), sau khi thực thi xong sẽ chạm hạn cuối -> chuyển vào expired (Đến hạn)
    r_fixed_term = client.post(
        "/recurring",
        headers=headers,
        json={
            "category_id": cat_swim["id"],
            "wallet_id": wallet["id"],
            "amount": "100000.00",
            "type": "expense",
            "description": "Khóa học ngắn hạn",
            "frequency": "daily",
            "start_date": yesterday.isoformat(),
            "end_date": today.isoformat(),
        },
    ).json()
    proc = client.post("/recurring/process", headers=headers)
    assert proc.status_code == 200
    assert proc.json()["deactivated_rules_count"] == 1

    # Kiểm tra 3 bộ lọc lifecycle_status hoàn toàn tách biệt (không trùng lặp)
    active_items = client.get(
        "/recurring", headers=headers, params={"lifecycle_status": "active"}
    ).json()["items"]
    expired_items = client.get(
        "/recurring", headers=headers, params={"lifecycle_status": "expired"}
    ).json()["items"]
    paused_items = client.get(
        "/recurring", headers=headers, params={"lifecycle_status": "paused"}
    ).json()["items"]

    assert [item["id"] for item in active_items] == [r_active["id"]]
    assert [item["id"] for item in expired_items] == [r_fixed_term["id"]]
    assert [item["id"] for item in paused_items] == [r_seasonal["id"]]
