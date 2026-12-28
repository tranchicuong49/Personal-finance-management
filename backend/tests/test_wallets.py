"""Kiểm thử nhóm Wallet Management - UC-24 -> UC-28."""

from decimal import Decimal

from app.models.wallet import Wallet


def test_create_wallet_success_and_defaults_uc24(client, make_user_and_headers):
    """UC-24 (BR-01, BR-02, BR-21, BR-24): Tạo ví với đầy đủ thông tin và với giá trị mặc định."""
    # Guest chưa xác thực -> 401
    assert (
        client.post(
            "/wallets",
            json={"name": "Tiền mặt", "type": "cash"},
        ).status_code
        == 401
    )

    _, headers = make_user_and_headers("wallet_u1", "wallet1@example.com")

    # 1. Tạo ví với đầy đủ trường (cắt khoảng trắng tên ví, số dư Decimal 2 chữ số thập phân)
    bank_resp = client.post(
        "/wallets",
        headers=headers,
        json={
            "name": "  Vietcombank Chính  ",
            "type": "bank",
            "initial_balance": "12500000.50",
            "icon": "  landmark  ",
            "color": "  #4f46e5  ",
        },
    )
    assert bank_resp.status_code == 201
    bank = bank_resp.json()
    assert bank["name"] == "Vietcombank Chính"
    assert bank["type"] == "bank"
    assert Decimal(bank["initial_balance"]) == Decimal("12500000.50")
    assert Decimal(bank["current_balance"]) == Decimal("12500000.50")
    assert bank["icon"] == "landmark"
    assert bank["color"] == "#4f46e5"
    assert bank["is_archived"] is False
    assert "created_at" in bank
    assert "user_id" not in bank

    # 2. Tạo ví chỉ truyền trường bắt buộc (initial_balance mặc định 0.00, chuỗi rỗng icon/color -> None)
    cash_resp = client.post(
        "/wallets",
        headers=headers,
        json={
            "name": "Tiền mặt",
            "type": "cash",
            "icon": "   ",
            "color": "",
        },
    )
    assert cash_resp.status_code == 201
    cash = cash_resp.json()
    assert cash["name"] == "Tiền mặt"
    assert cash["type"] == "cash"
    assert Decimal(cash["initial_balance"]) == Decimal("0.00")
    assert Decimal(cash["current_balance"]) == Decimal("0.00")
    assert cash["icon"] is None
    assert cash["color"] is None
    assert cash["is_archived"] is False


def test_create_wallet_uniqueness_and_validation_uc24(client, make_user_and_headers):
    """UC-24 (BR-01, BR-21, BR-24): Kiểm tra trùng tên ví trong cùng User (409), khác User (201) và dữ liệu lỗi (422)."""
    _, headers_a = make_user_and_headers("wallet_a", "walleta@example.com")
    _, headers_b = make_user_and_headers("wallet_b", "walletb@example.com")

    first = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví MoMo", "type": "ewallet", "initial_balance": "500000"},
    )
    assert first.status_code == 201

    # BR-24: Trùng tên ví trong cùng tài khoản (kể cả khác type hoặc có khoảng trắng thừa) -> 409 Conflict
    dup_same_type = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "  Ví MoMo  ", "type": "ewallet"},
    )
    assert dup_same_type.status_code == 409

    dup_diff_type = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví MoMo", "type": "other"},
    )
    assert dup_diff_type.status_code == 409

    # BR-01 & BR-24: User B được phép tạo ví trùng tên "Ví MoMo" độc lập -> 201 Created
    other_user_ok = client.post(
        "/wallets",
        headers=headers_b,
        json={"name": "Ví MoMo", "type": "ewallet"},
    )
    assert other_user_ok.status_code == 201

    # Kiểm tra các ràng buộc dữ liệu không hợp lệ -> 422 Unprocessable Entity
    invalid_payloads = [
        {"name": "   ", "type": "cash"},
        {"name": "Ví lỗi loại", "type": "crypto"},
        {"name": "Ví âm tiền", "type": "cash", "initial_balance": "-0.01"},
        {"name": "Ví lẻ 3 số", "type": "cash", "initial_balance": "1000.123"},
    ]
    for bad_payload in invalid_payloads:
        resp = client.post("/wallets", headers=headers_a, json=bad_payload)
        assert resp.status_code == 422, bad_payload


def test_get_wallets_dynamic_balance_and_archived_uc25(
    client,
    db_session,
    make_user_and_headers,
):
    """UC-25 (BR-01, BR-11, BR-21, BR-25): Danh sách ví, chi tiết ví, số dư động theo giao dịch và loại trừ ví archived khỏi total_balance."""
    # Guest chưa xác thực -> 401
    assert client.get("/wallets").status_code == 401
    assert client.get("/wallets/1").status_code == 401

    _, headers_a = make_user_and_headers("getw_a", "getwa@example.com")
    _, headers_b = make_user_and_headers("getw_b", "getwb@example.com")

    # Tài khoản mới chưa tạo ví -> 200 OK, total_balance = 0.00, items = []
    empty_resp = client.get("/wallets", headers=headers_a)
    assert empty_resp.status_code == 200
    assert empty_resp.json() == {"total_balance": "0.00", "items": []}

    # Tạo 3 ví cho User A: Ngân hàng (10tr), Thẻ tín dụng (0đ), Ví cũ sẽ lưu trữ (2tr)
    w_bank = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Techcombank", "type": "bank", "initial_balance": "10000000.00"},
    ).json()
    w_credit = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Thẻ Visa", "type": "credit", "initial_balance": "3000000.00"},
    ).json()
    w_old = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví heo đất cũ", "type": "cash", "initial_balance": "2000000.00"},
    ).json()

    # Tạo ví của User B (không được lọt sang User A và User A không được gắn giao dịch vào ví B)
    w_b = client.post(
        "/wallets",
        headers=headers_b,
        json={"name": "Ví riêng User B", "type": "bank", "initial_balance": "99000000.00"},
    ).json()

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

    # BR-11: User A tạo giao dịch gắn wallet_id của User B -> 404
    cross_wallet_tx = client.post(
        "/transactions",
        headers=headers_a,
        json={
            "category_id": cat_food["id"],
            "wallet_id": w_b["id"],
            "amount": "50000.00",
            "type": "expense",
            "transaction_date": "2026-12-20",
        },
    )
    assert cross_wallet_tx.status_code == 404

    # Phát sinh giao dịch cho User A:
    # - Techcombank: +15,000,000 (thu) - 3,500,000.50 (chi) => current = 21,499,999.50
    # - Thẻ Visa: 3,000,000.00 - 1,200,000.00 (chi) => current = 1,800,000.00
    # - 1 giao dịch không chọn ví (wallet_id = None) => không cộng/trừ vào ví nào
    tx_payloads = [
        (cat_salary["id"], w_bank["id"], "15000000.00", "income"),
        (cat_food["id"], w_bank["id"], "3500000.50", "expense"),
        (cat_food["id"], w_credit["id"], "1200000.00", "expense"),
        (cat_food["id"], None, "800000.00", "expense"),
    ]
    created_tx_ids = []
    for cid, wid, amt, ttype in tx_payloads:
        r = client.post(
            "/transactions",
            headers=headers_a,
            json={
                "category_id": cid,
                "wallet_id": wid,
                "amount": amt,
                "type": ttype,
                "transaction_date": "2026-12-21",
            },
        )
        assert r.status_code == 201
        created_tx_ids.append(r.json()["id"])

    # Lọc giao dịch theo wallet_id
    bank_txs = client.get(
        "/transactions",
        headers=headers_a,
        params={"wallet_id": w_bank["id"]},
    )
    assert bank_txs.status_code == 200
    assert bank_txs.json()["total"] == 2

    # Đánh dấu ví w_old là archived trong DB để kiểm thử quy tắc tính tổng tài sản ví đang hoạt động
    old_wallet_obj = db_session.get(Wallet, w_old["id"])
    assert old_wallet_obj is not None
    old_wallet_obj.is_archived = True
    db_session.commit()

    # 1. GET /wallets (mặc định include_archived=True): trả đủ 3 ví, nhưng total_balance chỉ cộng 2 ví active
    # total_balance = 21,499,999.50 + 1,800,000.00 = 23,299,999.50 (không cộng 2,000,000 của ví archived)
    list_all = client.get("/wallets", headers=headers_a)
    assert list_all.status_code == 200
    body_all = list_all.json()
    assert Decimal(body_all["total_balance"]) == Decimal("23299999.50")
    assert len(body_all["items"]) == 3
    assert Decimal(body_all["items"][0]["current_balance"]) == Decimal("21499999.50")
    assert Decimal(body_all["items"][1]["current_balance"]) == Decimal("1800000.00")
    assert Decimal(body_all["items"][2]["current_balance"]) == Decimal("2000000.00")
    assert body_all["items"][2]["is_archived"] is True

    # 2. GET /wallets?include_archived=false: ẩn ví đã lưu trữ khỏi items, giữ nguyên total_balance
    list_active = client.get(
        "/wallets",
        headers=headers_a,
        params={"include_archived": "false"},
    )
    assert list_active.status_code == 200
    body_active = list_active.json()
    assert Decimal(body_active["total_balance"]) == Decimal("23299999.50")
    assert [w["id"] for w in body_active["items"]] == [w_bank["id"], w_credit["id"]]

    # 3. GET /wallets/{wallet_id}: chính chủ xem được số dư thực tế; xem ví người khác hoặc không tồn tại -> 404
    detail_bank = client.get(f"/wallets/{w_bank['id']}", headers=headers_a)
    assert detail_bank.status_code == 200
    assert Decimal(detail_bank.json()["current_balance"]) == Decimal("21499999.50")

    assert client.get(f"/wallets/{w_b['id']}", headers=headers_a).status_code == 404
    assert client.get("/wallets/999999", headers=headers_a).status_code == 404

    # 4. Khi xóa hoặc sửa giao dịch gắn ví -> current_balance tự động cập nhật ngay lập tức
    assert client.delete(f"/transactions/{created_tx_ids[2]}", headers=headers_a).status_code == 204
    detail_credit = client.get(f"/wallets/{w_credit['id']}", headers=headers_a)
    assert Decimal(detail_credit.json()["current_balance"]) == Decimal("3000000.00")


def test_update_wallet_uc26(client, make_user_and_headers):
    """UC-26 (BR-01, BR-21, BR-24, BR-25): Cập nhật từng phần ví, tính lại số dư động, lưu trữ ví và kiểm tra lỗi."""
    _, headers_a = make_user_and_headers("updw_a", "updwa@example.com")
    _, headers_b = make_user_and_headers("updw_b", "updwb@example.com")

    w1 = client.post(
        "/wallets",
        headers=headers_a,
        json={
            "name": "Ví Tiền mặt",
            "type": "cash",
            "initial_balance": "1000000.00",
            "icon": "wallet",
            "color": "#10b981",
        },
    ).json()
    w2 = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "MoMo", "type": "ewallet", "initial_balance": "500000.00"},
    ).json()
    w_b = client.post(
        "/wallets",
        headers=headers_b,
        json={"name": "ZaloPay B", "type": "ewallet", "initial_balance": "300000.00"},
    ).json()

    # Guest chưa xác thực -> 401
    assert client.patch(f"/wallets/{w1['id']}", json={"name": "Mới"}).status_code == 401

    # Phát sinh 1 giao dịch chi 200,000 trên w1 => current_balance ban đầu = 800,000.00
    cat_exp = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Ăn trưa", "type": "expense"},
    ).json()
    assert (
        client.post(
            "/transactions",
            headers=headers_a,
            json={
                "category_id": cat_exp["id"],
                "wallet_id": w1["id"],
                "amount": "200000.00",
                "type": "expense",
                "transaction_date": "2026-12-23",
            },
        ).status_code
        == 201
    )

    # 1. Cập nhật điều chỉnh initial_balance từ 1tr -> 2.5tr, đổi tên/loại và xóa icon về None
    # => current_balance phải lập tức cập nhật động thành 2,500,000 - 200,000 = 2,300,000.00
    upd_resp = client.patch(
        f"/wallets/{w1['id']}",
        headers=headers_a,
        json={
            "name": "  ZaloPay B  ",
            "type": "bank",
            "initial_balance": "2500000.00",
            "icon": "   ",
            "color": None,
        },
    )
    assert upd_resp.status_code == 200
    upd_body = upd_resp.json()
    assert upd_body["name"] == "ZaloPay B"  # Trùng tên với User B hoàn toàn hợp lệ
    assert upd_body["type"] == "bank"
    assert Decimal(upd_body["initial_balance"]) == Decimal("2500000.00")
    assert Decimal(upd_body["current_balance"]) == Decimal("2300000.00")
    assert upd_body["icon"] is None
    assert upd_body["color"] is None
    assert upd_body["is_archived"] is False

    # 2. Gửi lại đúng tên hiện tại của chính ví đó (idempotent) -> 200 OK, không báo lỗi 409
    same_name = client.patch(
        f"/wallets/{w1['id']}",
        headers=headers_a,
        json={"name": "ZaloPay B"},
    )
    assert same_name.status_code == 200

    # 3. Lưu trữ ví w1 (is_archived = True) -> tổng tài sản active chỉ còn lại ví w2 (500,000.00)
    archive_resp = client.patch(
        f"/wallets/{w1['id']}",
        headers=headers_a,
        json={"is_archived": True},
    )
    assert archive_resp.status_code == 200
    assert archive_resp.json()["is_archived"] is True

    after_archive = client.get("/wallets", headers=headers_a).json()
    assert Decimal(after_archive["total_balance"]) == Decimal("500000.00")

    # Khôi phục ví w1 (is_archived = False) -> tổng tài sản active tăng lại thành 2,800,000.00
    unarchive_resp = client.patch(
        f"/wallets/{w1['id']}",
        headers=headers_a,
        json={"is_archived": False},
    )
    assert unarchive_resp.status_code == 200
    assert Decimal(client.get("/wallets", headers=headers_a).json()["total_balance"]) == Decimal(
        "2800000.00"
    )

    # 4. BR-24: Đổi tên trùng với ví khác (w2: "MoMo") của cùng User A -> 409 Conflict
    dup_resp = client.patch(
        f"/wallets/{w1['id']}",
        headers=headers_a,
        json={"name": "  MoMo  "},
    )
    assert dup_resp.status_code == 409

    # 5. BR-01: Cập nhật ví của User B hoặc ví không tồn tại -> 404 Not Found
    assert (
        client.patch(f"/wallets/{w_b['id']}", headers=headers_a, json={"name": "Hack"}).status_code
        == 404
    )
    assert (
        client.patch("/wallets/999999", headers=headers_a, json={"name": "Không có"}).status_code
        == 404
    )

    # 6. Kiểm tra lỗi dữ liệu đầu vào -> 422 Unprocessable Entity
    invalid_patches = [
        {},
        {"name": None},
        {"name": "   "},
        {"type": None},
        {"type": "invalid_type"},
        {"initial_balance": None},
        {"initial_balance": "-100"},
        {"is_archived": None},
        {"extra_field": "not_allowed"},
    ]
    for bad in invalid_patches:
        r = client.patch(f"/wallets/{w1['id']}", headers=headers_a, json=bad)
        assert r.status_code == 422, bad


def test_delete_wallet_and_br26_uc27(client, make_user_and_headers):
    """UC-27 (BR-01, BR-26): Chặn xóa ví đang có giao dịch (409); xóa ví rỗng trả 204 và cập nhật tổng tài sản."""
    _, headers_a = make_user_and_headers("delw_a", "delwa@example.com")
    _, headers_b = make_user_and_headers("delw_b", "delwb@example.com")

    used_wallet = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "VietinBank", "type": "bank", "initial_balance": "5000000.00"},
    ).json()
    unused_wallet = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví phụ", "type": "cash", "initial_balance": "300000.00"},
    ).json()

    # Guest chưa xác thực -> 401
    assert client.delete(f"/wallets/{unused_wallet['id']}").status_code == 401

    cat_exp = client.post(
        "/categories",
        headers=headers_a,
        json={"name": "Hóa đơn", "type": "expense"},
    ).json()
    tx = client.post(
        "/transactions",
        headers=headers_a,
        json={
            "category_id": cat_exp["id"],
            "wallet_id": used_wallet["id"],
            "amount": "500000.00",
            "type": "expense",
            "transaction_date": "2026-12-23",
        },
    ).json()

    # 1. BR-26: Ví đang có giao dịch tham chiếu -> 409 Conflict, ví vẫn còn nguyên
    del_in_use = client.delete(f"/wallets/{used_wallet['id']}", headers=headers_a)
    assert del_in_use.status_code == 409
    assert client.get(f"/wallets/{used_wallet['id']}", headers=headers_a).status_code == 200

    # 2. BR-01: User B xóa ví của User A hoặc xóa ví không tồn tại -> 404 Not Found
    assert client.delete(f"/wallets/{unused_wallet['id']}", headers=headers_b).status_code == 404
    assert client.delete("/wallets/999999", headers=headers_a).status_code == 404

    # 3. Xóa ví chưa phát sinh giao dịch -> 204 No Content, GET chi tiết trả 404, tổng số dư trừ đúng 300k
    del_unused = client.delete(f"/wallets/{unused_wallet['id']}", headers=headers_a)
    assert del_unused.status_code == 204
    assert del_unused.content == b""
    assert client.get(f"/wallets/{unused_wallet['id']}", headers=headers_a).status_code == 404

    remaining = client.get("/wallets", headers=headers_a).json()
    assert len(remaining["items"]) == 1
    assert Decimal(remaining["total_balance"]) == Decimal("4500000.00")

    # 4. Khi gỡ liên kết ví khỏi giao dịch (wallet_id = None), ví used_wallet được phép xóa -> 204
    detach = client.patch(
        f"/transactions/{tx['id']}",
        headers=headers_a,
        json={"wallet_id": None},
    )
    assert detach.status_code == 200
    assert detach.json()["wallet_id"] is None

    del_after_detach = client.delete(f"/wallets/{used_wallet['id']}", headers=headers_a)
    assert del_after_detach.status_code == 204
    assert client.get("/wallets", headers=headers_a).json() == {
        "total_balance": "0.00",
        "items": [],
    }


def test_transfer_between_wallets_and_statistics_isolation_uc28(
    client,
    make_user_and_headers,
):
    """UC-28 (BR-01, BR-16, BR-25, BR-26, BR-27): Chuyển tiền nội bộ giữa 2 ví, không tính vào thu/chi và chặn xóa ví đã chuyển."""
    _, headers_a = make_user_and_headers("trf_a", "trfa@example.com")
    _, headers_b = make_user_and_headers("trf_b", "trfb@example.com")

    w_bank = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Vietcombank", "type": "bank", "initial_balance": "10000000.00"},
    ).json()
    w_cash = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Tiền mặt", "type": "cash", "initial_balance": "500000.00"},
    ).json()
    w_momo = client.post(
        "/wallets",
        headers=headers_a,
        json={"name": "Ví MoMo", "type": "ewallet", "initial_balance": "200000.00"},
    ).json()
    w_b = client.post(
        "/wallets",
        headers=headers_b,
        json={"name": "Ví User B", "type": "bank", "initial_balance": "8000000.00"},
    ).json()

    # Guest chưa xác thực -> 401
    assert (
        client.post(
            "/wallets/transfers",
            json={
                "from_wallet_id": w_bank["id"],
                "to_wallet_id": w_cash["id"],
                "amount": "100000.00",
                "transfer_date": "2026-12-23",
            },
        ).status_code
        == 401
    )
    assert client.get("/wallets/transfers").status_code == 401

    # 1. BR-27: Chuyển vào chính ví nguồn -> 400 Bad Request
    same_wallet_resp = client.post(
        "/wallets/transfers",
        headers=headers_a,
        json={
            "from_wallet_id": w_bank["id"],
            "to_wallet_id": w_bank["id"],
            "amount": "500000.00",
            "transfer_date": "2026-12-23",
        },
    )
    assert same_wallet_resp.status_code == 400

    # 2. BR-01 & BR-27: Chuyển sang ví của User B hoặc từ ví không tồn tại -> 404 Not Found
    cross_user_resp = client.post(
        "/wallets/transfers",
        headers=headers_a,
        json={
            "from_wallet_id": w_bank["id"],
            "to_wallet_id": w_b["id"],
            "amount": "500000.00",
            "transfer_date": "2026-12-23",
        },
    )
    assert cross_user_resp.status_code == 404

    # 3. Số tiền <= 0 -> 422
    assert (
        client.post(
            "/wallets/transfers",
            headers=headers_a,
            json={
                "from_wallet_id": w_bank["id"],
                "to_wallet_id": w_cash["id"],
                "amount": "0",
                "transfer_date": "2026-12-23",
            },
        ).status_code
        == 422
    )

    # 4. Chuyển tiền hợp lệ: Rút ATM 2,000,000 từ Vietcombank sang Tiền mặt + Nạp MoMo 500,000 từ Vietcombank
    t1_resp = client.post(
        "/wallets/transfers",
        headers=headers_a,
        json={
            "from_wallet_id": w_bank["id"],
            "to_wallet_id": w_cash["id"],
            "amount": "2000000.00",
            "description": "  Rút tiền ATM  ",
            "transfer_date": "2026-12-22",
        },
    )
    assert t1_resp.status_code == 201
    t1 = t1_resp.json()
    assert t1["description"] == "Rút tiền ATM"
    assert "user_id" not in t1

    t2_resp = client.post(
        "/wallets/transfers",
        headers=headers_a,
        json={
            "from_wallet_id": w_bank["id"],
            "to_wallet_id": w_momo["id"],
            "amount": "500000.00",
            "description": "   ",
            "transfer_date": "2026-12-23",
        },
    )
    assert t2_resp.status_code == 201
    t2 = t2_resp.json()
    assert t2["description"] is None

    # Kiểm tra số dư từng ví:
    # - Vietcombank: 10,000,000 - 2,000,000 - 500,000 = 7,500,000.00
    # - Tiền mặt: 500,000 + 2,000,000 = 2,500,000.00
    # - Ví MoMo: 200,000 + 500,000 = 700,000.00
    # - Tổng tài sản ròng (total_balance) không đổi: 10,700,000.00
    wallets_after = client.get("/wallets", headers=headers_a).json()
    assert Decimal(wallets_after["total_balance"]) == Decimal("10700000.00")
    balances_by_id = {
        w["id"]: Decimal(w["current_balance"]) for w in wallets_after["items"]
    }
    assert balances_by_id[w_bank["id"]] == Decimal("7500000.00")
    assert balances_by_id[w_cash["id"]] == Decimal("2500000.00")
    assert balances_by_id[w_momo["id"]] == Decimal("700000.00")

    # 5. BR-16 & BR-27: Tuyệt đối KHÔNG làm phát sinh Thu nhập hay Chi tiêu trong thống kê tài chính!
    stats_bal = client.get("/statistics/balance", headers=headers_a).json()
    assert stats_bal == {
        "total_income": "0.00",
        "total_expense": "0.00",
        "balance": "0.00",
    }

    # 6. Lịch sử chuyển ví & lọc theo wallet_id / khoảng ngày
    all_transfers = client.get("/wallets/transfers", headers=headers_a).json()
    assert all_transfers["total"] == 2
    assert all_transfers["items"][0]["id"] == t2["id"]  # desc theo ngày

    cash_transfers = client.get(
        "/wallets/transfers",
        headers=headers_a,
        params={"wallet_id": w_cash["id"]},
    ).json()
    assert cash_transfers["total"] == 1
    assert cash_transfers["items"][0]["id"] == t1["id"]

    assert (
        client.get(
            "/wallets/transfers",
            headers=headers_a,
            params={"date_from": "2026-12-25", "date_to": "2026-12-01"},
        ).status_code
        == 400
    )

    # 7. BR-26: Không cho xóa ví đã tham gia chuyển khoản (dù làm ví nguồn hay ví đích) -> 409 Conflict
    assert client.delete(f"/wallets/{w_momo['id']}", headers=headers_a).status_code == 409
    assert client.delete(f"/wallets/{w_bank['id']}", headers=headers_a).status_code == 409

    # 8. Hủy/xóa giao dịch chuyển ví t2 (User B xóa -> 404; User A xóa -> 204):
    # Số dư Vietcombank hoàn lại 8,000,000.00, MoMo về 200,000.00 và ví MoMo xóa được!
    assert (
        client.delete(f"/wallets/transfers/{t2['id']}", headers=headers_b).status_code
        == 404
    )
    del_trf = client.delete(f"/wallets/transfers/{t2['id']}", headers=headers_a)
    assert del_trf.status_code == 204

    assert Decimal(
        client.get(f"/wallets/{w_bank['id']}", headers=headers_a).json()["current_balance"]
    ) == Decimal("8000000.00")
    assert Decimal(
        client.get(f"/wallets/{w_momo['id']}", headers=headers_a).json()["current_balance"]
    ) == Decimal("200000.00")
    assert client.delete(f"/wallets/{w_momo['id']}", headers=headers_a).status_code == 204


def test_wallet_non_negative_balance_guard_br25(client, make_user_and_headers):
    """BR-25: Chặn tuyệt đối mọi thao tác làm số dư thực tế của ví bị âm (< 0) trên toàn bộ các module."""
    _, headers = make_user_and_headers("guard_w", "guardw@example.com")

    w1 = client.post(
        "/wallets",
        headers=headers,
        json={"name": "Tiền trong ví", "type": "cash", "initial_balance": "1000000.00"},
    ).json()
    w2 = client.post(
        "/wallets",
        headers=headers,
        json={"name": "MB Bank", "type": "bank", "initial_balance": "500000.00"},
    ).json()
    cat_exp = client.post(
        "/categories",
        headers=headers,
        json={"name": "Mua sắm", "type": "expense"},
    ).json()

    # 1. Chi tiêu vượt số dư ví (2,000,000 > 1,000,000) -> 400 Bad Request, số dư ví vẫn bảo toàn 1,000,000
    over_tx = client.post(
        "/transactions",
        headers=headers,
        json={
            "category_id": cat_exp["id"],
            "wallet_id": w1["id"],
            "amount": "2000000.00",
            "type": "expense",
            "transaction_date": "2026-12-28",
        },
    )
    assert over_tx.status_code == 400
    assert "1 000 000 ₫" in over_tx.json()["detail"]

    # 2. Chuyển tiền nội bộ vượt số dư ví nguồn (1,500,000 > 1,000,000) -> 400 Bad Request
    over_trf = client.post(
        "/wallets/transfers",
        headers=headers,
        json={
            "from_wallet_id": w1["id"],
            "to_wallet_id": w2["id"],
            "amount": "1500000.00",
            "transfer_date": "2026-12-28",
        },
    )
    assert over_trf.status_code == 400

    # 3. Cho vay xuất từ ví vượt số dư ví -> 400 Bad Request
    over_lend = client.post(
        "/debts",
        headers=headers,
        json={
            "person_name": "Bạn mượn quá ví",
            "type": "lend",
            "principal_amount": "1200000.00",
            "wallet_id": w1["id"],
            "start_date": "2026-12-28",
        },
    )
    assert over_lend.status_code == 400

    # 4. Chi tiêu hợp lệ 600,000 (còn 400,000), sau đó cố sửa giảm initial_balance xuống 300,000 (khiến ví âm -300k) -> 400
    ok_tx = client.post(
        "/transactions",
        headers=headers,
        json={
            "category_id": cat_exp["id"],
            "wallet_id": w1["id"],
            "amount": "600000.00",
            "type": "expense",
            "transaction_date": "2026-12-28",
        },
    )
    assert ok_tx.status_code == 201

    bad_init = client.patch(
        f"/wallets/{w1['id']}",
        headers=headers,
        json={"initial_balance": "300000.00"},
    )
    assert bad_init.status_code == 400

    assert Decimal(
        client.get(f"/wallets/{w1['id']}", headers=headers).json()["current_balance"]
    ) == Decimal("400000.00")
