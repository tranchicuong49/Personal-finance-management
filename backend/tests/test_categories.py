"""Kiểm thử nhóm Category Management & Default Onboarding Categories (UC-06 -> UC-10, BR-23)."""


def test_create_and_list_categories(client, make_user_and_headers):
    """UC-06 & UC-07 (BR-05, BR-06, BR-07): Tạo và lấy danh sách danh mục theo từng user."""
    _, headers_a = make_user_and_headers("cat_user_a", "cata@example.com")
    _, headers_b = make_user_and_headers("cat_user_b", "catb@example.com")

    # Chưa có danh mục -> trả [] (200)
    empty_resp = client.get("/categories", headers=headers_a)
    assert empty_resp.status_code == 200
    assert empty_resp.json() == []

    # Tạo danh mục hợp lệ, cắt khoảng trắng, không lộ user_id
    c1 = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "  Ăn uống  ", "type": "expense"},
    )
    assert c1.status_code == 201
    assert c1.json()["name"] == "Ăn uống"
    assert c1.json()["type"] == "expense"
    assert "user_id" not in c1.json()

    # BR-07: Trùng tên + cùng loại trong cùng user -> 409
    dup_same_type = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Ăn uống", "type": "expense"},
    )
    assert dup_same_type.status_code == 409

    # Trùng tên nhưng KHÁC loại -> được phép (201)
    same_name_diff_type = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Ăn uống", "type": "income"},
    )
    assert same_name_diff_type.status_code == 201

    # BR-05: User khác tạo trùng tên + cùng loại vẫn được phép (201)
    other_user_cat = client.post(
        "/categories",
        headers=headers_b,
        json={"name": "Ăn uống", "type": "expense"},
    )
    assert other_user_cat.status_code == 201

    # BR-06: Loại danh mục không hợp lệ -> 422
    bad_type = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Khác", "type": "transfer"},
    )
    assert bad_type.status_code == 422

    # UC-07: User A chỉ thấy đúng 2 danh mục của mình, sắp xếp theo id tăng dần
    list_a = client.get("/categories", headers=headers_a)
    assert list_a.status_code == 200
    items_a = list_a.json()
    assert len(items_a) == 2
    assert [item["id"] for item in items_a] == sorted(item["id"] for item in items_a)


def test_get_category_detail_and_isolation(client, make_user_and_headers):
    """UC-08 (BR-01, BR-05): Xem chi tiết danh mục; danh mục của người khác trả 404 (không trả 403)."""
    _, headers_a = make_user_and_headers("detail_a", "detaila@example.com")
    _, headers_b = make_user_and_headers("detail_b", "detailb@example.com")

    created = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Lương", "type": "income"},
    ).json()
    cat_id = created["id"]

    # Chính chủ xem -> 200
    own_resp = client.get(f"/categories/{cat_id}", headers=headers_a)
    assert own_resp.status_code == 200
    assert own_resp.json()["name"] == "Lương"

    # User khác xem -> 404
    other_resp = client.get(f"/categories/{cat_id}", headers=headers_b)
    assert other_resp.status_code == 404

    # Không tồn tại -> 404
    missing_resp = client.get("/categories/99999", headers=headers_a)
    assert missing_resp.status_code == 404


def test_update_category_and_br22(client, make_user_and_headers):
    """UC-09 (BR-07, BR-22): Đổi tên luôn được phép; đổi loại bị chặn 409 khi đã có giao dịch."""
    _, headers = make_user_and_headers("upd_cat", "updcat@example.com")

    cat1 = client.post(
        "/categories",
        headers=headers,
        json={"name": "Ăn trưa", "type": "expense"},
    ).json()
    cat2 = client.post(
        "/categories",
        headers=headers,
        json={"name": "Đi lại", "type": "expense"},
    ).json()

    # Body rỗng -> 422
    assert client.patch(f"/categories/{cat1['id']}", headers=headers, json={}).status_code == 422

    # Đổi sang tên trùng với cat2 cùng loại -> 409
    dup_upd = client.patch(
        f"/categories/{cat1['id']}",
        headers=headers,
        json={"name": "Đi lại"},
    )
    assert dup_upd.status_code == 409

    # Chưa có giao dịch -> đổi loại sang income thành công (200)
    type_ok = client.patch(
        f"/categories/{cat1['id']}",
        headers=headers,
        json={"name": "Thưởng", "type": "income"},
    )
    assert type_ok.status_code == 200
    assert type_ok.json()["type"] == "income"

    # Gắn 1 giao dịch vào cat2
    tx_resp = client.post(
        "/transactions",
        headers=headers,
        json={
            "category_id": cat2["id"],
            "amount": "30000.00",
            "type": "expense",
            "description": "Xe buýt",
            "transaction_date": "2026-12-10",
        },
    )
    assert tx_resp.status_code == 201

    # Đã có giao dịch: đổi TÊN vẫn được phép (200)
    rename_used = client.patch(
        f"/categories/{cat2['id']}",
        headers=headers,
        json={"name": "Di chuyển"},
    )
    assert rename_used.status_code == 200
    assert rename_used.json()["name"] == "Di chuyển"

    # BR-22: Đã có giao dịch: đổi LOẠI bị chặn 409
    retype_used = client.patch(
        f"/categories/{cat2['id']}",
        headers=headers,
        json={"type": "income"},
    )
    assert retype_used.status_code == 409


def test_delete_category_and_br08(client, make_user_and_headers):
    """UC-10 (BR-05, BR-08): Chặn xóa danh mục đang có giao dịch (409); xóa thành công trả 204."""
    _, headers_a = make_user_and_headers("del_cat_a", "delcata@example.com")
    _, headers_b = make_user_and_headers("del_cat_b", "delcatb@example.com")

    used_cat = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Tiền nhà", "type": "expense"},
    ).json()
    unused_cat = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Giải trí", "type": "expense"},
    ).json()

    client.post(
        "/transactions",
        headers=headers_a,
        json={
            "category_id": used_cat["id"],
            "amount": "3000000.00",
            "type": "expense",
            "transaction_date": "2026-12-01",
        },
    )

    # BR-08: Danh mục đang được giao dịch tham chiếu -> 409
    del_used = client.delete(f"/categories/{used_cat['id']}", headers=headers_a)
    assert del_used.status_code == 409

    # BR-05: User B xóa danh mục của User A -> 404
    del_other = client.delete(f"/categories/{unused_cat['id']}", headers=headers_b)
    assert del_other.status_code == 404

    # Xóa danh mục chưa dùng -> 204 No Content, sau đó GET trả 404
    del_ok = client.delete(f"/categories/{unused_cat['id']}", headers=headers_a)
    assert del_ok.status_code == 204
    assert del_ok.content == b""
    assert client.get(f"/categories/{unused_cat['id']}", headers=headers_a).status_code == 404


def test_default_categories_seeded_on_register_br23(
    client,
    make_user_and_headers,
):
    """BR-23: Đăng ký tài khoản mới tự động có sẵn 15 danh mục cơ bản (10 chi + 5 thu), hỗ trợ lọc theo type và xóa bình thường."""
    _, headers = make_user_and_headers(
        "onboard_user",
        "onboard@example.com",
        keep_default_categories=True,
    )

    all_cats = client.get("/categories", headers=headers).json()
    assert len(all_cats) == 15

    exp_cats = client.get(
        "/categories",
        headers=headers,
        params={"type": "expense"},
    ).json()
    inc_cats = client.get(
        "/categories",
        headers=headers,
        params={"type": "income"},
    ).json()
    assert len(exp_cats) == 10
    assert len(inc_cats) == 5
    assert {c["name"]: c["icon"] for c in inc_cats} == {
        "Lương": "banknote",
        "Thưởng & Phụ cấp": "award",
        "Kinh doanh & Freelance": "briefcase",
        "Đầu tư & Tiền lãi": "trending-up",
        "Thu nhập khác": "coins",
    }

    # Tạo danh mục mới có chọn icon thể thao (racket) và cập nhật sang icon bơi lội (swim)
    custom_resp = client.post(
        "/categories",
        headers=headers,
        json={"name": "Cầu lông cuối tuần", "type": "expense", "icon": "racket"},
    )
    assert custom_resp.status_code == 201
    custom_cat = custom_resp.json()
    assert custom_cat["icon"] == "racket"

    upd_icon = client.patch(
        f"/categories/{custom_cat['id']}",
        headers=headers,
        json={"icon": "swim"},
    )
    assert upd_icon.status_code == 200
    assert upd_icon.json()["icon"] == "swim"

    # Người dùng xóa 2 danh mục mặc định chưa sử dụng -> xóa vĩnh viễn
    assert client.delete(f"/categories/{exp_cats[0]['id']}", headers=headers).status_code == 204
    assert client.delete(f"/categories/{inc_cats[0]['id']}", headers=headers).status_code == 204
    assert len(client.get("/categories", headers=headers).json()) == 14
