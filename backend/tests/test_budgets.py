"""Kiểm thử nhóm Budget Management - UC-29 -> UC-32."""

from datetime import date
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


def test_get_monthly_budgets_progress_sorting_and_isolation_uc30(
    client,
    make_user_and_headers,
):
    """UC-30 (BR-01, BR-17, BR-30): Tổng hợp ngân sách tháng, sắp xếp theo mức độ rủi ro, loại trừ chi ngoài ngân sách và cô lập user."""
    # Guest chưa xác thực -> 401
    assert client.get("/budgets").status_code == 401
    assert client.get("/budgets/1").status_code == 401

    _, headers_a = make_user_and_headers("getb_a", "getba@example.com")
    _, headers_b = make_user_and_headers("getb_b", "getbb@example.com")

    # 1. Tháng chưa có ngân sách nào (kiểm tra mặc định không truyền year/month -> lấy tháng hiện tại)
    today = date.today()
    empty_resp = client.get("/budgets", headers=headers_a)
    assert empty_resp.status_code == 200
    assert empty_resp.json() == {
        "year": today.year,
        "month": today.month,
        "total_limit": "0.00",
        "total_spent": "0.00",
        "total_remaining": "0.00",
        "overall_usage_percentage": "0.00",
        "overall_alert_status": "safe",
        "exceeded_count": 0,
        "warning_count": 0,
        "items": [],
    }

    # Tạo 4 danh mục chi tiêu cho User A (chỉ đặt ngân sách cho 3 danh mục đầu, danh mục thứ 4 không đặt ngân sách)
    cat_food = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Ăn uống", "type": "expense"},
    ).json()
    cat_util = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Điện nước", "type": "expense"},
    ).json()
    cat_play = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Giải trí", "type": "expense"},
    ).json()
    cat_unbudgeted = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Chi đột xuất", "type": "expense"},
    ).json()

    # Thiết lập 3 ngân sách cho tháng 02/2024 (năm nhuận 29 ngày):
    # - Ăn uống: hạn mức 2,000,000
    # - Điện nước: hạn mức 1,000,000
    # - Giải trí: hạn mức 1,000,000
    # => total_limit = 4,000,000.00
    b_food = client.post(
        "/budgets",
        headers=headers_a,
        json={
            "category_id": cat_food["id"],
            "year": 2024,
            "month": 2,
            "limit_amount": "2000000.00",
        },
    ).json()
    b_util = client.post(
        "/budgets",
        headers=headers_a,
        json={
            "category_id": cat_util["id"],
            "year": 2024,
            "month": 2,
            "limit_amount": "1000000.00",
        },
    ).json()
    b_play = client.post(
        "/budgets",
        headers=headers_a,
        json={
            "category_id": cat_play["id"],
            "year": 2024,
            "month": 2,
            "limit_amount": "1000000.00",
        },
    ).json()

    # Ngân sách & giao dịch nhiễu của User B trong cùng tháng 02/2024
    cat_b = client.post(
        "/categories",
        headers=headers_b,
        json={"name": "Ăn uống B", "type": "expense"},
    ).json()
    b_other = client.post(
        "/budgets",
        headers=headers_b,
        json={
            "category_id": cat_b["id"],
            "year": 2024,
            "month": 2,
            "limit_amount": "9000000.00",
        },
    ).json()

    # Phát sinh giao dịch cho User A:
    # - Ăn uống: 800,000 / 2,000,000 = 40.00% ('safe')
    # - Điện nước: 850,000 / 1,000,000 = 85.00% ('warning') - tính cả ngày nhuận 29/02/2024
    # - Giải trí: 1,200,000 / 1,000,000 = 120.00% ('exceeded')
    # - Chi đột xuất (KHÔNG đặt ngân sách): 5,000,000 -> không được cộng lẫn vào total_spent ngân sách!
    # - Ăn uống sang tháng 03/2024: 900,000 -> không cộng vào tháng 02/2024!
    tx_rows = [
        (cat_food["id"], "800000.00", "2024-02-10"),
        (cat_util["id"], "350000.00", "2024-02-15"),
        (cat_util["id"], "500000.00", "2024-02-29"),
        (cat_play["id"], "1200000.00", "2024-02-20"),
        (cat_unbudgeted["id"], "5000000.00", "2024-02-18"),
        (cat_food["id"], "900000.00", "2024-03-01"),
    ]
    for cid, amt, tdate in tx_rows:
        assert (
            client.post(
                "/transactions",
                headers=headers_a,
                json={
                    "category_id": cid,
                    "amount": amt,
                    "type": "expense",
                    "transaction_date": tdate,
                },
            ).status_code
            == 201
        )

    # 2. Truy vấn GET /budgets?year=2024&month=2
    # total_limit = 4,000,000 | total_spent = 800k + 850k + 1200k = 2,850,000 (71.25% -> 'safe')
    # Thứ tự items sắp xếp giảm dần theo % sử dụng: Giải trí (120%) -> Điện nước (85%) -> Ăn uống (40%)
    feb_resp = client.get(
        "/budgets",
        headers=headers_a,
        params={"year": 2024, "month": 2},
    )
    assert feb_resp.status_code == 200
    feb = feb_resp.json()
    assert feb["year"] == 2024
    assert feb["month"] == 2
    assert Decimal(feb["total_limit"]) == Decimal("4000000.00")
    assert Decimal(feb["total_spent"]) == Decimal("2850000.00")
    assert Decimal(feb["total_remaining"]) == Decimal("1150000.00")
    assert Decimal(feb["overall_usage_percentage"]) == Decimal("71.25")
    assert feb["overall_alert_status"] == "safe"
    assert feb["exceeded_count"] == 1
    assert feb["warning_count"] == 1

    assert [item["id"] for item in feb["items"]] == [
        b_play["id"],
        b_util["id"],
        b_food["id"],
    ]
    assert [item["alert_status"] for item in feb["items"]] == [
        "exceeded",
        "warning",
        "safe",
    ]

    # 3. Thêm giao dịch ăn uống 400,000 -> tổng chi ngân sách tăng lên 3,250,000 / 4,000,000 = 81.25% -> overall 'warning'
    assert (
        client.post(
            "/transactions",
            headers=headers_a,
            json={
                "category_id": cat_food["id"],
                "amount": "400000.00",
                "type": "expense",
                "transaction_date": "2024-02-25",
            },
        ).status_code
        == 201
    )
    feb_updated = client.get(
        "/budgets",
        headers=headers_a,
        params={"year": 2024, "month": 2},
    ).json()
    assert Decimal(feb_updated["total_spent"]) == Decimal("3250000.00")
    assert feb_updated["overall_alert_status"] == "warning"

    # 4. Xem chi tiết GET /budgets/{budget_id}: chính chủ -> 200; User khác hoặc không tồn tại -> 404
    detail_food = client.get(f"/budgets/{b_food['id']}", headers=headers_a)
    assert detail_food.status_code == 200
    assert Decimal(detail_food.json()["spent_amount"]) == Decimal("1200000.00")
    assert Decimal(detail_food.json()["usage_percentage"]) == Decimal("60.00")

    assert client.get(f"/budgets/{b_other['id']}", headers=headers_a).status_code == 404
    assert client.get("/budgets/999999", headers=headers_a).status_code == 404


def test_update_budget_alert_transition_and_validation_uc31(
    client,
    make_user_and_headers,
):
    """UC-31 (BR-01, BR-09, BR-21, BR-30): Điều chỉnh hạn mức làm thay đổi động mức cảnh báo và khoá cứng khóa định danh."""
    _, headers_a = make_user_and_headers("updb_a", "updba@example.com")
    _, headers_b = make_user_and_headers("updb_b", "updbb@example.com")

    cat_food = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Ăn uống", "type": "expense"},
    ).json()
    cat_b = client.post(
        "/categories",
        headers=headers_b,
        json={"name": "Ăn uống B", "type": "expense"},
    ).json()

    # Phát sinh chi tiêu 1,200,000 trong tháng 12/2026 cho User A
    assert (
        client.post(
            "/transactions",
            headers=headers_a,
            json={
                "category_id": cat_food["id"],
                "amount": "1200000.00",
                "type": "expense",
                "transaction_date": "2026-12-15",
            },
        ).status_code
        == 201
    )

    # Tạo ngân sách ban đầu 1,000,000 -> đang vượt trần 120.00% ('exceeded')
    budget_a = client.post(
        "/budgets",
        headers=headers_a,
        json={
            "category_id": cat_food["id"],
            "year": 2026,
            "month": 12,
            "limit_amount": "1000000.00",
        },
    ).json()
    assert budget_a["alert_status"] == "exceeded"

    budget_b = client.post(
        "/budgets",
        headers=headers_b,
        json={
            "category_id": cat_b["id"],
            "year": 2026,
            "month": 12,
            "limit_amount": "2000000.00",
        },
    ).json()

    # Guest chưa xác thực -> 401
    assert (
        client.patch(
            f"/budgets/{budget_a['id']}",
            json={"limit_amount": "1500000.00"},
        ).status_code
        == 401
    )

    # 1. Nâng hạn mức lên 1,500,000 -> thực chi 1,200,000 chiếm đúng 80.00% -> hạ xuống 'warning'
    to_warning = client.patch(
        f"/budgets/{budget_a['id']}",
        headers=headers_a,
        json={"limit_amount": "1500000.00"},
    )
    assert to_warning.status_code == 200
    w_body = to_warning.json()
    assert Decimal(w_body["limit_amount"]) == Decimal("1500000.00")
    assert Decimal(w_body["spent_amount"]) == Decimal("1200000.00")
    assert Decimal(w_body["remaining_amount"]) == Decimal("300000.00")
    assert Decimal(w_body["usage_percentage"]) == Decimal("80.00")
    assert w_body["alert_status"] == "warning"

    # 2. Nâng tiếp hạn mức lên 2,400,000 -> thực chi 1,200,000 chiếm 50.00% -> về 'safe'
    to_safe = client.patch(
        f"/budgets/{budget_a['id']}",
        headers=headers_a,
        json={"limit_amount": "2400000.00"},
    )
    assert to_safe.status_code == 200
    s_body = to_safe.json()
    assert Decimal(s_body["remaining_amount"]) == Decimal("1200000.00")
    assert Decimal(s_body["usage_percentage"]) == Decimal("50.00")
    assert s_body["alert_status"] == "safe"

    # Kiểm tra GET /budgets tháng 12/2026 phản ánh ngay hạn mức mới & exceeded_count/warning_count = 0
    monthly_summary = client.get(
        "/budgets",
        headers=headers_a,
        params={"year": 2026, "month": 12},
    ).json()
    assert Decimal(monthly_summary["total_limit"]) == Decimal("2400000.00")
    assert monthly_summary["exceeded_count"] == 0
    assert monthly_summary["warning_count"] == 0

    # 3. BR-01: Sửa ngân sách của User B hoặc ID không tồn tại -> 404 Not Found
    assert (
        client.patch(
            f"/budgets/{budget_b['id']}",
            headers=headers_a,
            json={"limit_amount": "500000.00"},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            "/budgets/999999",
            headers=headers_a,
            json={"limit_amount": "500000.00"},
        ).status_code
        == 404
    )

    # 4. Kiểm tra dữ liệu không hợp lệ & cấm sửa khóa định danh (category_id, year, month) -> 422
    invalid_patches = [
        {},
        {"limit_amount": None},
        {"limit_amount": "0"},
        {"limit_amount": "-1000"},
        {"limit_amount": "1500.555"},
        {"limit_amount": "2000000.00", "month": 11},
        {"limit_amount": "2000000.00", "year": 2027},
        {"limit_amount": "2000000.00", "category_id": cat_food["id"]},
    ]
    for bad in invalid_patches:
        r = client.patch(f"/budgets/{budget_a['id']}", headers=headers_a, json=bad)
        assert r.status_code == 422, bad


def test_delete_budget_preserves_transactions_and_unlocks_category_uc32(
    client,
    make_user_and_headers,
):
    """UC-32 (BR-01, BR-08): Xóa ngân sách trả 204, giữ nguyên giao dịch đã chi và giải phóng khóa xóa danh mục rỗng."""
    _, headers_a = make_user_and_headers("delb_a", "delba@example.com")
    _, headers_b = make_user_and_headers("delb_b", "delbb@example.com")

    cat_food = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Ăn uống", "type": "expense"},
    ).json()
    cat_unused = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Dự phòng", "type": "expense"},
    ).json()

    tx = client.post(
        "/transactions",
        headers=headers_a,
        json={
            "category_id": cat_food["id"],
            "amount": "450000.00",
            "type": "expense",
            "transaction_date": "2026-12-24",
        },
    ).json()

    b_food = client.post(
        "/budgets",
        headers=headers_a,
        json={
            "category_id": cat_food["id"],
            "year": 2026,
            "month": 12,
            "limit_amount": "1500000.00",
        },
    ).json()
    b_unused = client.post(
        "/budgets",
        headers=headers_a,
        json={
            "category_id": cat_unused["id"],
            "year": 2026,
            "month": 12,
            "limit_amount": "500000.00",
        },
    ).json()

    # Guest chưa xác thực -> 401
    assert client.delete(f"/budgets/{b_food['id']}").status_code == 401

    # 1. BR-01: User B xóa ngân sách của User A hoặc xóa ID không tồn tại -> 404 Not Found
    assert client.delete(f"/budgets/{b_food['id']}", headers=headers_b).status_code == 404
    assert client.delete("/budgets/999999", headers=headers_a).status_code == 404

    # 2. Xóa ngân sách b_food (danh mục đã có giao dịch) -> 204 No Content
    del_food = client.delete(f"/budgets/{b_food['id']}", headers=headers_a)
    assert del_food.status_code == 204
    assert del_food.content == b""
    assert client.get(f"/budgets/{b_food['id']}", headers=headers_a).status_code == 404

    # Giao dịch gốc và thống kê chi tiêu vẫn được bảo toàn nguyên vẹn 100%
    assert client.get(f"/transactions/{tx['id']}", headers=headers_a).status_code == 200
    assert Decimal(
        client.get("/statistics/total-expense", headers=headers_a).json()["total_expense"]
    ) == Decimal("450000.00")

    # Tổng ngân sách tháng 12/2026 giảm từ 2,000,000 xuống còn 500,000 (chỉ còn b_unused)
    # và total_spent của kế hoạch ngân sách về 0.00 (vì cat_food không còn nằm trong kế hoạch ngân sách)
    monthly_after = client.get(
        "/budgets",
        headers=headers_a,
        params={"year": 2026, "month": 12},
    ).json()
    assert Decimal(monthly_after["total_limit"]) == Decimal("500000.00")
    assert Decimal(monthly_after["total_spent"]) == Decimal("0.00")
    assert len(monthly_after["items"]) == 1

    # 3. Trước khi xóa b_unused: cat_unused chưa có giao dịch nhưng đang vướng b_unused nên không xóa được (409)
    assert (
        client.delete(f"/categories/{cat_unused['id']}", headers=headers_a).status_code
        == 409
    )

    # Sau khi xóa ngân sách b_unused -> khóa tham chiếu được giải phóng, xóa cat_unused thành công (204)!
    assert client.delete(f"/budgets/{b_unused['id']}", headers=headers_a).status_code == 204
    assert (
        client.delete(f"/categories/{cat_unused['id']}", headers=headers_a).status_code
        == 204
    )
