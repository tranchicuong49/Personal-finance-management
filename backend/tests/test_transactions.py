"""Kiểm thử nhóm Transaction Management (UC-11 -> UC-16, UC-37)."""

import csv
from decimal import Decimal
import io


def test_create_transaction_and_business_rules(client, make_user_and_headers):
    """UC-11 (BR-09 -> BR-12, BR-21): Tạo giao dịch, kiểm tra Decimal, ngày tương lai, quyền sở hữu và khớp loại."""
    _, headers_a = make_user_and_headers("tx_a", "txa@example.com")
    _, headers_b = make_user_and_headers("tx_b", "txb@example.com")

    cat_exp_a = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Ăn uống", "type": "expense"},
    ).json()
    cat_exp_b = client.post(
        "/categories",
        headers=headers_b,
        json={"name": "Ăn uống B", "type": "expense"},
    ).json()

    # Tạo giao dịch hợp lệ (ngày tương lai BR-12, description chỉ khoảng trắng -> None, Decimal BR-21)
    ok_resp = client.post(
        "/transactions",
        headers=headers_a,
        json={
            "category_id": cat_exp_a["id"],
            "amount": "50000.50",
            "type": "expense",
            "description": "   ",
            "transaction_date": "2030-01-15",
        },
    )
    assert ok_resp.status_code == 201
    body = ok_resp.json()
    assert Decimal(body["amount"]) == Decimal("50000.50")
    assert body["description"] is None
    assert body["transaction_date"] == "2030-01-15"
    assert "user_id" not in body

    # BR-11: Dùng danh mục của User B -> 404
    other_cat_resp = client.post(
        "/transactions",
        headers=headers_a,
        json={
            "category_id": cat_exp_b["id"],
            "amount": "10000",
            "type": "expense",
            "transaction_date": "2026-12-11",
        },
    )
    assert other_cat_resp.status_code == 404

    # BR-11: Loại giao dịch không khớp loại danh mục -> 400
    mismatch_resp = client.post(
        "/transactions",
        headers=headers_a,
        json={
            "category_id": cat_exp_a["id"],
            "amount": "10000",
            "type": "income",
            "transaction_date": "2026-12-11",
        },
    )
    assert mismatch_resp.status_code == 400

    # BR-09 & BR-21: Số tiền <= 0 hoặc quá 2 chữ số thập phân -> 422
    for bad_amount in (0, -100, "50000.555"):
        bad_resp = client.post(
            "/transactions",
            headers=headers_a,
            json={
                "category_id": cat_exp_a["id"],
                "amount": bad_amount,
                "type": "expense",
                "transaction_date": "2026-12-11",
            },
        )
        assert bad_resp.status_code == 422


def test_list_and_filter_transactions(client, make_user_and_headers):
    """UC-12 & UC-16 (BR-14): Phân trang, sắp xếp ổn định và lọc kết hợp AND."""
    _, headers_a = make_user_and_headers("filter_a", "filtera@example.com")
    _, headers_b = make_user_and_headers("filter_b", "filterb@example.com")

    cat_food = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Ăn uống", "type": "expense"},
    ).json()
    cat_move = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Đi lại", "type": "expense"},
    ).json()
    cat_salary = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Lương", "type": "income"},
    ).json()
    cat_b = client.post(
        "/categories",
        headers=headers_b,
        json={"name": "Riêng B", "type": "expense"},
    ).json()

    # Tạo 4 giao dịch cho User A và 1 giao dịch cho User B
    samples = [
        (cat_food["id"], "40000.00", "expense", "2026-12-01"),
        (cat_food["id"], "60000.00", "expense", "2026-12-10"),
        (cat_move["id"], "30000.00", "expense", "2026-12-10"),
        (cat_salary["id"], "15000000.00", "income", "2026-12-15"),
    ]
    for cid, amt, ttype, tdate in samples:
        r = client.post(
            "/transactions",
            headers=headers_a,
            json={
                "category_id": cid,
                "amount": amt,
                "type": ttype,
                "transaction_date": tdate,
            },
        )
        assert r.status_code == 201

    client.post(
        "/transactions",
        headers=headers_b,
        json={
            "category_id": cat_b["id"],
            "amount": "999999.00",
            "type": "expense",
            "transaction_date": "2026-12-10",
        },
    )

    # Phân trang: page=1, page_size=2, order=desc -> chỉ đếm 4 giao dịch của User A
    p1 = client.get(
        "/transactions",
        headers=headers_a,
        params={"page": 1, "page_size": 2, "order": "desc"},
    )
    assert p1.status_code == 200
    assert p1.json()["total"] == 4
    assert len(p1.json()["items"]) == 2
    assert p1.json()["items"][0]["transaction_date"] == "2026-12-15"

    # Lọc kết hợp: expense + cat_food + khoảng ngày 2026-12-05 -> 2026-12-31
    filtered = client.get(
        "/transactions",
        headers=headers_a,
        params={
            "type": "expense",
            "category_id": cat_food["id"],
            "date_from": "2026-12-05",
            "date_to": "2026-12-31",
        },
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert Decimal(filtered.json()["items"][0]["amount"]) == Decimal("60000.00")

    # Lọc theo category_id của người khác -> không lỗi, trả rỗng
    other_cat_filter = client.get(
        "/transactions",
        headers=headers_a,
        params={"category_id": cat_b["id"]},
    )
    assert other_cat_filter.status_code == 200
    assert other_cat_filter.json()["total"] == 0
    assert other_cat_filter.json()["items"] == []

    # date_from > date_to -> 400
    bad_range = client.get(
        "/transactions",
        headers=headers_a,
        params={"date_from": "2026-12-20", "date_to": "2026-12-01"},
    )
    assert bad_range.status_code == 400


def test_get_update_and_delete_transaction(client, make_user_and_headers):
    """UC-13, UC-14, UC-15 (BR-11, BR-13, BR-14): Xem chi tiết, cập nhật và xóa vĩnh viễn giao dịch."""
    _, headers_a = make_user_and_headers("crud_tx_a", "crudtxa@example.com")
    _, headers_b = make_user_and_headers("crud_tx_b", "crudtxb@example.com")

    cat_exp = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Ăn sáng", "type": "expense"},
    ).json()
    cat_inc = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Thưởng", "type": "income"},
    ).json()

    tx = client.post(
        "/transactions",
        headers=headers_a,
        json={
            "category_id": cat_exp["id"],
            "amount": "35000.00",
            "type": "expense",
            "description": "Phở bò",
            "transaction_date": "2026-12-11",
        },
    ).json()
    tx_id = tx["id"]

    # UC-13: Chính chủ xem -> 200; User B xem -> 404
    assert client.get(f"/transactions/{tx_id}", headers=headers_a).status_code == 200
    assert client.get(f"/transactions/{tx_id}", headers=headers_b).status_code == 404

    # UC-14: Body rỗng hoặc gửi null cho amount -> 422
    assert client.patch(f"/transactions/{tx_id}", headers=headers_a, json={}).status_code == 422
    assert (
        client.patch(f"/transactions/{tx_id}", headers=headers_a, json={"amount": None}).status_code
        == 422
    )

    # UC-14: Đổi riêng type mà giữ category cũ khác loại -> 400
    only_type = client.patch(
        f"/transactions/{tx_id}",
        headers=headers_a,
        json={"type": "income"},
    )
    assert only_type.status_code == 400

    # UC-14: Xóa description về None + đổi đồng thời category_id & type hợp lệ -> 200
    updated = client.patch(
        f"/transactions/{tx_id}",
        headers=headers_a,
        json={
            "category_id": cat_inc["id"],
            "type": "income",
            "amount": "500000.00",
            "description": None,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["category_id"] == cat_inc["id"]
    assert updated.json()["type"] == "income"
    assert updated.json()["description"] is None
    assert Decimal(updated.json()["amount"]) == Decimal("500000.00")

    # UC-15: User B xóa -> 404; User A xóa -> 204 Hard Delete
    assert client.delete(f"/transactions/{tx_id}", headers=headers_b).status_code == 404
    del_resp = client.delete(f"/transactions/{tx_id}", headers=headers_a)
    assert del_resp.status_code == 204
    assert del_resp.content == b""

    # Sau khi xóa: GET chi tiết ra 404, danh sách còn total=0, danh mục vẫn còn nguyên
    assert client.get(f"/transactions/{tx_id}", headers=headers_a).status_code == 404
    assert client.get("/transactions", headers=headers_a).json()["total"] == 0
    assert client.get(f"/categories/{cat_inc['id']}", headers=headers_a).status_code == 200


def test_search_keyword_and_amount_range_filters(client, make_user_and_headers):
    """UC-16 mở rộng: Tìm kiếm từ khóa không phân biệt hoa/thường (kể cả ký tự %, _) và lọc khoảng tiền."""
    _, headers = make_user_and_headers("kw_user", "kw@example.com")

    cat_food = client.post(
        "/categories",
        headers=headers,
        json={"name": "Ăn uống", "type": "expense"},
    ).json()

    rows = [
        ("45000.00", "Ăn sáng Phở Bò tái"),
        ("120000.00", "Giảm giá 50% buffet trưa"),
        ("350000.00", "Mua đồ gia_dụng siêu thị"),
        ("80000.00", None),
    ]
    for amt, desc in rows:
        resp = client.post(
            "/transactions",
            headers=headers,
            json={
                "category_id": cat_food["id"],
                "amount": amt,
                "type": "expense",
                "description": desc,
                "transaction_date": "2026-12-18",
            },
        )
        assert resp.status_code == 201

    # Tìm từ khóa tiếng Việt không phân biệt hoa/thường + có khoảng trắng hai đầu
    kw_resp = client.get(
        "/transactions",
        headers=headers,
        params={"keyword": "  ăn sáng phở  "},
    )
    assert kw_resp.status_code == 200
    assert kw_resp.json()["total"] == 1
    assert Decimal(kw_resp.json()["items"][0]["amount"]) == Decimal("45000.00")

    # Ký tự đặc biệt SQL LIKE (% và _) được escape đúng nghĩa đen, không khớp tràn lan
    pct_resp = client.get("/transactions", headers=headers, params={"keyword": "50%"})
    assert pct_resp.status_code == 200
    assert pct_resp.json()["total"] == 1
    assert "50%" in pct_resp.json()["items"][0]["description"]

    underscore_resp = client.get("/transactions", headers=headers, params={"keyword": "gia_dụng"})
    assert underscore_resp.status_code == 200
    assert underscore_resp.json()["total"] == 1

    # Lọc khoảng tiền min_amount .. max_amount
    range_resp = client.get(
        "/transactions",
        headers=headers,
        params={"min_amount": "50000", "max_amount": "200000"},
    )
    assert range_resp.status_code == 200
    assert range_resp.json()["total"] == 2

    # min_amount > max_amount -> 400
    bad_amt = client.get(
        "/transactions",
        headers=headers,
        params={"min_amount": "300000", "max_amount": "100000"},
    )
    assert bad_amt.status_code == 400


def test_export_transactions_csv_uc37(client, make_user_and_headers):
    """UC-37 (BR-01, BR-02, BR-14): Xuất CSV chuẩn UTF-8 BOM, không giới hạn trang, cô lập user và chống CSV Injection."""
    # Guest chưa đăng nhập -> 401
    assert client.get("/transactions/export").status_code == 401

    _, headers_a = make_user_and_headers("export_a", "exporta@example.com")
    _, headers_b = make_user_and_headers("export_b", "exportb@example.com")

    # Xuất khi chưa có giao dịch nào -> 200 OK, chỉ gồm dòng tiêu đề CSV + UTF-8 BOM
    empty_export = client.get("/transactions/export", headers=headers_a)
    assert empty_export.status_code == 200
    assert empty_export.content.startswith(b"\xef\xbb\xbf")
    assert "text/csv" in empty_export.headers["content-type"]
    assert "attachment; filename=" in empty_export.headers["content-disposition"]
    empty_rows = list(csv.reader(io.StringIO(empty_export.content.decode("utf-8-sig"))))
    assert empty_rows == [
        [
            "STT",
            "Ngày giao dịch",
            "Loại",
            "Danh mục",
            "Ví tiền",
            "Số tiền (VNĐ)",
            "Mô tả",
        ]
    ]

    wallet_bank = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Vietcombank", "type": "bank", "initial_balance": "5000000.00"},
    ).json()

    cat_food = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Ăn uống", "type": "expense"},
    ).json()
    cat_salary = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Lương thưởng", "type": "income"},
    ).json()
    cat_b = client.post(
        "/categories",
        headers=headers_b,
        json={"name": "Bí mật User B", "type": "expense"},
    ).json()

    # Tạo 25 giao dịch cho User A (vượt page_size mặc định 20 để chắc chắn export không bị cắt trang)
    for day in range(1, 25):
        r = client.post(
            "/transactions",
            headers=headers_a,
            json={
                "category_id": cat_food["id"],
                "amount": f"{day * 10000:.2f}",
                "type": "expense",
                "description": f"Bữa trưa ngày {day}",
                "transaction_date": f"2026-12-{day:02d}",
            },
        )
        assert r.status_code == 201

    # Thêm 1 giao dịch thu nhập gắn Ví Vietcombank & có chuỗi bắt đầu bằng '=' để kiểm thử chống Excel Formula Injection
    r_inc = client.post(
        "/transactions",
        headers=headers_a,
        json={
            "category_id": cat_salary["id"],
            "wallet_id": wallet_bank["id"],
            "amount": "20000000.50",
            "type": "income",
            "description": "=SUM(A1:A10)",
            "transaction_date": "2026-12-25",
        },
    )
    assert r_inc.status_code == 201

    # Tạo giao dịch của User B (không được phép lọt sang file CSV của User A)
    client.post(
        "/transactions",
        headers=headers_b,
        json={
            "category_id": cat_b["id"],
            "amount": "888888.00",
            "type": "expense",
            "description": "Giao dịch riêng của B",
            "transaction_date": "2026-12-15",
        },
    )

    # 1. Xuất toàn bộ giao dịch của User A theo thứ tự asc
    all_resp = client.get(
        "/transactions/export",
        headers=headers_a,
        params={"order": "asc"},
    )
    assert all_resp.status_code == 200
    assert all_resp.content.startswith(b"\xef\xbb\xbf")
    parsed_all = list(csv.DictReader(io.StringIO(all_resp.content.decode("utf-8-sig"))))
    assert len(parsed_all) == 25
    assert parsed_all[0]["STT"] == "1"
    assert parsed_all[0]["Ngày giao dịch"] == "01/12/2026"
    assert parsed_all[0]["Loại"] == "Chi tiêu"
    assert parsed_all[0]["Danh mục"] == "Ăn uống"
    assert parsed_all[0]["Ví tiền"] == ""
    assert parsed_all[0]["Số tiền (VNĐ)"] == "10000"
    assert parsed_all[-1]["STT"] == "25"
    assert parsed_all[-1]["Ngày giao dịch"] == "25/12/2026"
    assert parsed_all[-1]["Loại"] == "Thu nhập"
    assert parsed_all[-1]["Danh mục"] == "Lương thưởng"
    assert parsed_all[-1]["Ví tiền"] == "Vietcombank"
    assert parsed_all[-1]["Số tiền (VNĐ)"] == "20000000.50"
    # Chuỗi nguy hiểm '=SUM(A1:A10)' phải được escape dấu nháy đơn ở đầu
    assert parsed_all[-1]["Mô tả"] == "'=SUM(A1:A10)"

    # 2. Xuất có áp dụng bộ lọc kết hợp (khoảng ngày + loại + khoảng tiền + keyword)
    filtered_resp = client.get(
        "/transactions/export",
        headers=headers_a,
        params={
            "date_from": "2026-12-10",
            "date_to": "2026-12-20",
            "type": "expense",
            "min_amount": "120000",
            "max_amount": "150000",
            "keyword": "Bữa trưa",
        },
    )
    assert filtered_resp.status_code == 200
    assert (
        'filename="transactions_2026-12-10_to_2026-12-20.csv"'
        in filtered_resp.headers["content-disposition"]
    )
    parsed_filtered = list(
        csv.DictReader(io.StringIO(filtered_resp.content.decode("utf-8-sig")))
    )
    # Các ngày 12, 13, 14, 15 tương ứng 120k, 130k, 140k, 150k (sắp xếp mặc định desc)
    assert [row["Số tiền (VNĐ)"] for row in parsed_filtered] == [
        "150000",
        "140000",
        "130000",
        "120000",
    ]

    # 3. Kiểm tra lỗi khoảng lọc không hợp lệ trên endpoint export -> 400
    assert (
        client.get(
            "/transactions/export",
            headers=headers_a,
            params={"date_from": "2026-12-25", "date_to": "2026-12-01"},
        ).status_code
        == 400
    )
    assert (
        client.get(
            "/transactions/export",
            headers=headers_a,
            params={"min_amount": "500000", "max_amount": "100000"},
        ).status_code
        == 400
    )
