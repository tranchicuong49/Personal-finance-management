"""Kiểm thử nhóm Transaction Management (UC-11 -> UC-16)."""

from decimal import Decimal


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
