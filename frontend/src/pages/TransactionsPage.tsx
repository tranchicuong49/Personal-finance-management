import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Pencil,
  Plus,
  RotateCcw,
  Trash2,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import {
  extractErrorMessage,
  formatCurrency,
  formatDate,
  todayIsoDate,
} from "../lib/format";
import type {
  Category,
  Transaction,
  TransactionListResponse,
  TransactionType,
} from "../types/api";

const PAGE_SIZE = 10;

export function TransactionsPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [order, setOrder] = useState<"desc" | "asc">("desc");
  const [filterType, setFilterType] = useState<"" | TransactionType>("");
  const [filterCategoryId, setFilterCategoryId] = useState<string>("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Transaction | null>(null);
  const [txType, setTxType] = useState<TransactionType>("expense");
  const [categoryId, setCategoryId] = useState<string>("");
  const [amount, setAmount] = useState("");
  const [description, setDescription] = useState("");
  const [txDate, setTxDate] = useState(todayIsoDate());
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Tạo nhanh danh mục ngay trong modal giao dịch
  const [quickCatOpen, setQuickCatOpen] = useState(false);
  const [quickCatName, setQuickCatName] = useState("");
  const [creatingQuickCat, setCreatingQuickCat] = useState(false);

  const categoryMap = useMemo(() => {
    const map = new Map<number, Category>();
    for (const c of categories) {
      map.set(c.id, c);
    }
    return map;
  }, [categories]);

  const fetchCategories = useCallback(async () => {
    try {
      const res = await api.get<Category[]>("/categories");
      setCategories(res.data);
    } catch {
      // Sẽ hiển thị lỗi ở luồng chính nếu cần
    }
  }, []);

  const fetchTransactions = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number> = {
        page,
        page_size: PAGE_SIZE,
        order,
      };
      if (filterType) params.type = filterType;
      if (filterCategoryId) params.category_id = Number(filterCategoryId);
      if (dateFrom) params.date_from = dateFrom;
      if (dateTo) params.date_to = dateTo;

      const res = await api.get<TransactionListResponse>("/transactions", {
        params,
      });
      setTransactions(res.data.items);
      setTotal(res.data.total);
    } catch (err) {
      setError(extractErrorMessage(err, "Không thể tải danh sách giao dịch."));
    } finally {
      setLoading(false);
    }
  }, [page, order, filterType, filterCategoryId, dateFrom, dateTo]);

  useEffect(() => {
    void fetchCategories();
  }, [fetchCategories]);

  useEffect(() => {
    void fetchTransactions();
  }, [fetchTransactions]);

  const matchingModalCategories = useMemo(
    () => categories.filter((c) => c.type === txType),
    [categories, txType]
  );

  const handleModalTypeChange = (nextType: TransactionType) => {
    setTxType(nextType);
    const firstMatch = categories.find((c) => c.type === nextType);
    setCategoryId(firstMatch ? String(firstMatch.id) : "");
  };

  const openCreateModal = () => {
    setEditing(null);
    const defaultType: TransactionType = "expense";
    const firstExp = categories.find((c) => c.type === defaultType);
    const fallbackCat = firstExp || categories[0];
    const resolvedType = fallbackCat ? fallbackCat.type : defaultType;

    setTxType(resolvedType);
    setCategoryId(fallbackCat ? String(fallbackCat.id) : "");
    setAmount("");
    setDescription("");
    setTxDate(todayIsoDate());
    setFormError(null);
    setQuickCatOpen(!fallbackCat);
    setQuickCatName("");
    setModalOpen(true);
  };

  const handleQuickCreateCategory = async () => {
    const trimmed = quickCatName.trim();
    if (!trimmed) {
      setFormError("Vui lòng nhập tên danh mục muốn tạo nhanh.");
      return;
    }
    setFormError(null);
    setCreatingQuickCat(true);
    try {
      const res = await api.post<Category>("/categories", {
        name: trimmed,
        type: txType,
      });
      const newCat = res.data;
      setCategories((prev) => [...prev, newCat]);
      setCategoryId(String(newCat.id));
      setQuickCatName("");
      setQuickCatOpen(false);
    } catch (err) {
      setFormError(extractErrorMessage(err, "Không thể tạo nhanh danh mục."));
    } finally {
      setCreatingQuickCat(false);
    }
  };

  const openEditModal = (tx: Transaction) => {
    setEditing(tx);
    setTxType(tx.type);
    setCategoryId(String(tx.category_id));
    setAmount(tx.amount);
    setDescription(tx.description || "");
    setTxDate(tx.transaction_date);
    setFormError(null);
    setModalOpen(true);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!categoryId) {
      setFormError("Vui lòng tạo và chọn một danh mục phù hợp trước.");
      return;
    }
    setFormError(null);
    setSaving(true);
    try {
      const payload = {
        category_id: Number(categoryId),
        amount: amount.trim(),
        type: txType,
        description: description.trim() ? description.trim() : null,
        transaction_date: txDate,
      };
      if (editing) {
        await api.patch(`/transactions/${editing.id}`, payload);
      } else {
        await api.post("/transactions", payload);
      }
      setModalOpen(false);
      await fetchTransactions();
    } catch (err) {
      setFormError(extractErrorMessage(err, "Lưu giao dịch thất bại."));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (tx: Transaction) => {
    if (!window.confirm("Bạn có chắc muốn xóa vĩnh viễn giao dịch này?")) {
      return;
    }
    setError(null);
    try {
      await api.delete(`/transactions/${tx.id}`);
      if (transactions.length === 1 && page > 1) {
        setPage((p) => p - 1);
      } else {
        await fetchTransactions();
      }
    } catch (err) {
      setError(extractErrorMessage(err, "Không thể xóa giao dịch."));
    }
  };

  const resetFilters = () => {
    setFilterType("");
    setFilterCategoryId("");
    setDateFrom("");
    setDateTo("");
    setOrder("desc");
    setPage(1);
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-100">
            Lịch sử giao dịch
          </h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Ghi nhận, tìm kiếm và lọc toàn bộ các khoản thu chi cá nhân
          </p>
        </div>
        <button
          onClick={openCreateModal}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#F5B800] hover:bg-[#EAB308] text-[#111318] font-bold px-4 py-2.5 text-sm shadow-xs transition-colors cursor-pointer"
        >
          <Plus className="h-4 w-4" strokeWidth={2.5} />
          Thêm giao dịch
        </button>
      </div>

      {/* Bộ lọc (UC-16) */}
      <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-4 sm:p-5 shadow-xs">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div>
            <label className="block text-xs font-medium text-zinc-500 dark:text-zinc-400 mb-1">
              Từ ngày
            </label>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(1);
              }}
              className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3 py-2 text-sm focus:border-amber-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-zinc-500 dark:text-zinc-400 mb-1">
              Đến ngày
            </label>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
                setPage(1);
              }}
              className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3 py-2 text-sm focus:border-amber-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-zinc-500 dark:text-zinc-400 mb-1">
              Loại giao dịch
            </label>
            <select
              value={filterType}
              onChange={(e) => {
                setFilterType(e.target.value as "" | TransactionType);
                setPage(1);
              }}
              className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 px-3 py-2 text-sm bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 focus:border-amber-500 focus:outline-none"
            >
              <option value="">Tất cả loại</option>
              <option value="expense">Chi tiêu</option>
              <option value="income">Thu nhập</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-zinc-500 dark:text-zinc-400 mb-1">
              Danh mục
            </label>
            <select
              value={filterCategoryId}
              onChange={(e) => {
                setFilterCategoryId(e.target.value);
                setPage(1);
              }}
              className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 px-3 py-2 text-sm bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 focus:border-amber-500 focus:outline-none"
            >
              <option value="">Tất cả danh mục</option>
              {categories
                .filter((c) => !filterType || c.type === filterType)
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.type === "income" ? "Thu" : "Chi"})
                  </option>
                ))}
            </select>
          </div>

          <div className="flex items-end gap-2">
            <div className="flex-1">
              <label className="block text-xs font-medium text-zinc-500 dark:text-zinc-400 mb-1">
                Sắp xếp ngày
              </label>
              <select
                value={order}
                onChange={(e) => {
                  setOrder(e.target.value as "desc" | "asc");
                  setPage(1);
                }}
                className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 px-3 py-2 text-sm bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 focus:border-amber-500 focus:outline-none"
              >
                <option value="desc">Mới nhất</option>
                <option value="asc">Cũ nhất</option>
              </select>
            </div>
            <button
              type="button"
              onClick={resetFilters}
              title="Đặt lại bộ lọc"
              className="p-2.5 rounded-xl border border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 cursor-pointer"
            >
              <RotateCcw className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 px-4 py-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Bảng giao dịch (UC-12) */}
      <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] shadow-xs overflow-hidden">
        {loading ? (
          <div className="py-16 text-center text-sm text-zinc-500 dark:text-zinc-400">
            Đang tải giao dịch...
          </div>
        ) : transactions.length === 0 ? (
          <div className="py-16 text-center px-4">
            <p className="text-sm text-zinc-500 dark:text-zinc-400">
              Không có giao dịch nào phù hợp.
            </p>
            {categories.length === 0 && (
              <p className="text-xs text-zinc-400 dark:text-zinc-500 mt-2">
                Bạn cần{" "}
                <Link
                  to="/categories"
                  className="text-amber-600 dark:text-amber-400 font-semibold underline"
                >
                  tạo danh mục thu/chi
                </Link>{" "}
                trước khi thêm giao dịch đầu tiên.
              </p>
            )}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-zinc-100 dark:border-zinc-800 bg-zinc-50/80 dark:bg-[#12141A] text-xs font-semibold text-zinc-500 dark:text-zinc-400 uppercase">
                  <th className="py-3.5 px-4">Ngày</th>
                  <th className="py-3.5 px-4">Danh mục</th>
                  <th className="py-3.5 px-4">Mô tả</th>
                  <th className="py-3.5 px-4 text-right">Số tiền</th>
                  <th className="py-3.5 px-4 text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/80 text-sm">
                {transactions.map((tx) => {
                  const cat = categoryMap.get(tx.category_id);
                  const isIncome = tx.type === "income";
                  return (
                    <tr
                      key={tx.id}
                      className="hover:bg-zinc-50/80 dark:hover:bg-zinc-800/40 transition-colors"
                    >
                      <td className="py-3.5 px-4 whitespace-nowrap text-zinc-600 dark:text-zinc-400">
                        {formatDate(tx.transaction_date)}
                      </td>
                      <td className="py-3.5 px-4 whitespace-nowrap">
                        <span
                          className={`inline-flex items-center px-2.5 py-1 rounded-lg text-xs font-semibold ${
                            isIncome
                              ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                              : "bg-rose-500/10 text-rose-700 dark:text-rose-300"
                          }`}
                        >
                          {cat ? cat.name : `#${tx.category_id}`}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-zinc-700 dark:text-zinc-200 max-w-xs truncate">
                        {tx.description || (
                          <span className="text-zinc-400 dark:text-zinc-500 italic">
                            Không có mô tả
                          </span>
                        )}
                      </td>
                      <td
                        className={`py-3.5 px-4 whitespace-nowrap text-right font-semibold ${
                          isIncome
                            ? "text-emerald-600 dark:text-emerald-400"
                            : "text-rose-600 dark:text-rose-400"
                        }`}
                      >
                        {isIncome ? "+" : "-"}
                        {formatCurrency(tx.amount)}
                      </td>
                      <td className="py-3.5 px-4 whitespace-nowrap text-right">
                        <div className="inline-flex items-center gap-1">
                          <button
                            onClick={() => openEditModal(tx)}
                            title="Chỉnh sửa"
                            className="p-1.5 rounded-lg text-zinc-500 dark:text-zinc-400 hover:text-amber-600 dark:hover:text-amber-400 hover:bg-amber-500/10 cursor-pointer"
                          >
                            <Pencil className="h-4 w-4" />
                          </button>
                          <button
                            onClick={() => handleDelete(tx)}
                            title="Xóa"
                            className="p-1.5 rounded-lg text-zinc-500 dark:text-zinc-400 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-rose-500/10 cursor-pointer"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Thanh phân trang */}
        {total > 0 && (
          <div className="px-4 py-3 border-t border-zinc-100 dark:border-zinc-800 flex items-center justify-between text-xs text-zinc-500 dark:text-zinc-400">
            <span>
              Tổng cộng{" "}
              <strong className="text-zinc-800 dark:text-zinc-200">{total}</strong>{" "}
              giao dịch
              {" · "}Trang {page}/{totalPages}
            </span>
            <div className="flex items-center gap-1.5">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-zinc-200 dark:border-zinc-700 disabled:opacity-40 hover:bg-zinc-50 dark:hover:bg-zinc-800 cursor-pointer"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Trước
              </button>
              <button
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-zinc-200 dark:border-zinc-700 disabled:opacity-40 hover:bg-zinc-50 dark:hover:bg-zinc-800 cursor-pointer"
              >
                Sau
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Modal tạo / cập nhật giao dịch (UC-11, UC-14) */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[1px] flex items-center justify-center p-4">
          <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] shadow-xl w-full max-w-md p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">
                {editing ? "Cập nhật giao dịch" : "Ghi nhận giao dịch mới"}
              </h3>
              <button
                onClick={() => setModalOpen(false)}
                className="p-1.5 rounded-lg text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {formError && (
              <div className="mb-4 rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 px-3.5 py-2.5 text-sm text-rose-700 dark:text-rose-300">
                {formError}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Loại giao dịch
                </label>
                <div className="grid grid-cols-2 gap-2.5">
                  <button
                    type="button"
                    onClick={() => handleModalTypeChange("expense")}
                    className={`py-2 rounded-xl text-sm font-semibold border cursor-pointer ${
                      txType === "expense"
                        ? "bg-rose-500/10 border-rose-400/50 text-rose-700 dark:text-rose-300"
                        : "border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 hover:bg-zinc-50 dark:hover:bg-zinc-800"
                    }`}
                  >
                    Chi tiêu
                  </button>
                  <button
                    type="button"
                    onClick={() => handleModalTypeChange("income")}
                    className={`py-2 rounded-xl text-sm font-semibold border cursor-pointer ${
                      txType === "income"
                        ? "bg-emerald-500/10 border-emerald-400/50 text-emerald-700 dark:text-emerald-300"
                        : "border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 hover:bg-zinc-50 dark:hover:bg-zinc-800"
                    }`}
                  >
                    Thu nhập
                  </button>
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300">
                    Danh mục
                  </label>
                  <button
                    type="button"
                    onClick={() => setQuickCatOpen((v) => !v)}
                    className="text-xs font-bold text-amber-600 hover:text-amber-700 dark:text-amber-400 dark:hover:text-amber-300 cursor-pointer"
                  >
                    {quickCatOpen ? "Đóng tạo nhanh" : "+ Tạo danh mục mới"}
                  </button>
                </div>

                {quickCatOpen && (
                  <div className="mb-2.5 flex items-center gap-2 rounded-xl bg-amber-500/10 border border-amber-400/30 p-2.5">
                    <input
                      type="text"
                      maxLength={100}
                      value={quickCatName}
                      onChange={(e) => setQuickCatName(e.target.value)}
                      placeholder={`Tên danh mục ${
                        txType === "income" ? "thu nhập" : "chi tiêu"
                      } mới...`}
                      className="flex-1 rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3 py-1.5 text-xs focus:border-amber-500 focus:outline-none"
                    />
                    <button
                      type="button"
                      disabled={creatingQuickCat}
                      onClick={handleQuickCreateCategory}
                      className="rounded-lg bg-[#F5B800] hover:bg-[#EAB308] disabled:opacity-60 text-[#111318] font-bold px-3 py-1.5 text-xs whitespace-nowrap cursor-pointer"
                    >
                      {creatingQuickCat ? "Đang tạo..." : "Tạo & chọn"}
                    </button>
                  </div>
                )}

                {matchingModalCategories.length === 0 ? (
                  <p className="text-xs text-amber-700 dark:text-amber-300 bg-amber-500/10 border border-amber-400/30 rounded-xl px-3 py-2.5">
                    Bạn chưa có danh mục loại{" "}
                    <strong>{txType === "income" ? "Thu nhập" : "Chi tiêu"}</strong>.
                    Hãy nhập tên ở ô <strong>Tạo & chọn</strong> bên trên (hoặc vào mục{" "}
                    <Link to="/categories" className="underline font-semibold">
                      Danh mục
                    </Link>
                    ) để tạo danh mục đầu tiên.
                  </p>
                ) : (
                  <select
                    required
                    value={categoryId}
                    onChange={(e) => setCategoryId(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 px-3.5 py-2.5 text-sm bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 focus:border-amber-500 focus:outline-none"
                  >
                    {matchingModalCategories.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                )}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                    Số tiền (VNĐ)
                  </label>
                  <input
                    type="number"
                    required
                    min="0.01"
                    step="0.01"
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    placeholder="50000"
                    className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                    Ngày giao dịch
                  </label>
                  <input
                    type="date"
                    required
                    value={txDate}
                    onChange={(e) => setTxDate(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Mô tả (tùy chọn)
                </label>
                <input
                  type="text"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Ví dụ: Ăn trưa văn phòng"
                  className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none"
                />
              </div>

              <div className="flex justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-xl border border-zinc-200 dark:border-zinc-700 px-4 py-2 text-sm font-medium text-zinc-700 dark:text-zinc-300 hover:bg-zinc-50 dark:hover:bg-zinc-800 cursor-pointer"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={saving || matchingModalCategories.length === 0}
                  className="rounded-xl bg-[#F5B800] hover:bg-[#EAB308] disabled:opacity-60 text-[#111318] font-bold px-4 py-2 text-sm cursor-pointer"
                >
                  {saving ? "Đang lưu..." : editing ? "Cập nhật" : "Lưu giao dịch"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
