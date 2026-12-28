import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Pencil,
  Plus,
  Sparkles,
  Trash2,
  TrendingDown,
  TrendingUp,
  X,
} from "lucide-react";
import { api } from "../lib/api";
import { extractErrorMessage, formatDate } from "../lib/format";
import type {
  Category,
  CategorySeedResponse,
  TransactionType,
} from "../types/api";

export function CategoriesPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [seedingDefaults, setSeedingDefaults] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Category | null>(null);
  const [name, setName] = useState("");
  const [type, setType] = useState<TransactionType>("expense");
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const fetchCategories = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.get<Category[]>("/categories");
      setCategories(res.data);
    } catch (err) {
      setError(extractErrorMessage(err, "Không thể tải danh sách danh mục."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchCategories();
  }, [fetchCategories]);

  const openCreateModal = (defaultType: TransactionType = "expense") => {
    setEditing(null);
    setName("");
    setType(defaultType);
    setFormError(null);
    setModalOpen(true);
  };

  const openEditModal = (cat: Category) => {
    setEditing(cat);
    setName(cat.name);
    setType(cat.type);
    setFormError(null);
    setModalOpen(true);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSaving(true);
    try {
      if (editing) {
        await api.patch<Category>(`/categories/${editing.id}`, {
          name: name.trim(),
          type,
        });
      } else {
        await api.post<Category>("/categories", {
          name: name.trim(),
          type,
        });
      }
      setModalOpen(false);
      await fetchCategories();
    } catch (err) {
      setFormError(extractErrorMessage(err, "Lưu danh mục thất bại."));
    } finally {
      setSaving(false);
    }
  };

  const handleRestoreDefaults = async () => {
    setError(null);
    setSuccessMsg(null);
    setSeedingDefaults(true);
    try {
      const res = await api.post<CategorySeedResponse>(
        "/categories/seed-defaults"
      );
      setCategories(res.data.items);
      if (res.data.added_count > 0) {
        setSuccessMsg(
          `Đã bổ sung ${res.data.added_count} danh mục cơ bản mặc định vào tài khoản của bạn.`
        );
      } else {
        setSuccessMsg(
          "Tài khoản của bạn đã có đầy đủ toàn bộ 15 danh mục cơ bản mặc định."
        );
      }
    } catch (err) {
      setError(
        extractErrorMessage(err, "Không thể khôi phục danh mục mặc định.")
      );
    } finally {
      setSeedingDefaults(false);
    }
  };

  const handleDelete = async (cat: Category) => {
    if (!window.confirm(`Xóa danh mục "${cat.name}"?`)) {
      return;
    }
    setError(null);
    try {
      await api.delete(`/categories/${cat.id}`);
      await fetchCategories();
    } catch (err) {
      setError(extractErrorMessage(err, "Không thể xóa danh mục."));
    }
  };

  const expenseCategories = categories.filter((c) => c.type === "expense");
  const incomeCategories = categories.filter((c) => c.type === "income");

  const renderSection = (
    title: string,
    subtitle: string,
    items: Category[],
    sectionType: TransactionType
  ) => {
    const isExpense = sectionType === "expense";
    return (
      <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-6 shadow-xs flex flex-col">
        <div className="flex items-center justify-between gap-3 mb-5">
          <div className="flex items-center gap-2.5">
            <div
              className={`h-9 w-9 rounded-xl flex items-center justify-center ${
                isExpense
                  ? "bg-rose-500/10 text-rose-600 dark:text-rose-400"
                  : "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
              }`}
            >
              {isExpense ? (
                <TrendingDown className="h-5 w-5" />
              ) : (
                <TrendingUp className="h-5 w-5" />
              )}
            </div>
            <div>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">
                {title}
              </h2>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">{subtitle}</p>
            </div>
          </div>

          <button
            onClick={() => openCreateModal(sectionType)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-100 dark:bg-zinc-800 hover:bg-[#F5B800] hover:text-[#111318] dark:hover:bg-[#F5B800] dark:hover:text-[#111318] text-zinc-800 dark:text-zinc-200 font-semibold px-3 py-1.5 text-xs transition-colors cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            Thêm
          </button>
        </div>

        {items.length === 0 ? (
          <div className="py-10 text-center text-sm text-zinc-400 dark:text-zinc-500 border border-dashed border-zinc-200 dark:border-zinc-800 rounded-xl">
            Chưa có danh mục nào
          </div>
        ) : (
          <ul className="divide-y divide-zinc-100 dark:divide-zinc-800/80">
            {items.map((cat) => (
              <li
                key={cat.id}
                className="py-3 flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <p className="text-sm font-medium text-zinc-900 dark:text-zinc-100 truncate">
                    {cat.name}
                  </p>
                  <p className="text-xs text-zinc-400 dark:text-zinc-500">
                    Tạo ngày {formatDate(cat.created_at)}
                  </p>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <button
                    onClick={() => openEditModal(cat)}
                    title="Chỉnh sửa"
                    className="p-2 rounded-lg text-zinc-500 dark:text-zinc-400 hover:text-amber-600 dark:hover:text-amber-400 hover:bg-amber-500/10 transition-colors cursor-pointer"
                  >
                    <Pencil className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => handleDelete(cat)}
                    title="Xóa"
                    className="p-2 rounded-lg text-zinc-500 dark:text-zinc-400 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-rose-500/10 transition-colors cursor-pointer"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-100">
            Danh mục thu chi
          </h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Tổ chức các danh mục thu nhập và chi tiêu của riêng bạn
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            disabled={seedingDefaults}
            onClick={handleRestoreDefaults}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#121418] hover:bg-zinc-800 dark:bg-[#181B22] dark:hover:bg-zinc-800 disabled:opacity-50 text-amber-400 border border-zinc-800 dark:border-[#262A34] font-semibold px-4 py-2.5 text-sm shadow-xs transition-colors cursor-pointer"
          >
            <Sparkles className="h-4 w-4" />
            {seedingDefaults ? "Đang bổ sung..." : "Khôi phục mặc định"}
          </button>

          <button
            onClick={() => openCreateModal("expense")}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#F5B800] hover:bg-[#EAB308] text-[#111318] font-bold px-4 py-2.5 text-sm shadow-xs transition-colors cursor-pointer"
          >
            <Plus className="h-4 w-4" strokeWidth={2.5} />
            Tạo danh mục mới
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 px-4 py-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {successMsg && (
        <div className="rounded-xl bg-emerald-50 dark:bg-emerald-500/10 border border-emerald-200 dark:border-emerald-500/30 px-4 py-3 text-sm text-emerald-700 dark:text-emerald-300">
          {successMsg}
        </div>
      )}

      {loading ? (
        <div className="py-16 text-center text-sm text-zinc-500 dark:text-zinc-400">
          Đang tải danh mục...
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {renderSection(
            "Danh mục Chi tiêu",
            `${expenseCategories.length} danh mục`,
            expenseCategories,
            "expense"
          )}
          {renderSection(
            "Danh mục Thu nhập",
            `${incomeCategories.length} danh mục`,
            incomeCategories,
            "income"
          )}
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[1px] flex items-center justify-center p-4">
          <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] shadow-xl w-full max-w-md p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">
                {editing ? "Cập nhật danh mục" : "Tạo danh mục mới"}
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
                  Tên danh mục
                </label>
                <input
                  type="text"
                  required
                  maxLength={100}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Ví dụ: Ăn uống, Lương tháng..."
                  className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none focus:ring-2 focus:ring-amber-500/20"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Loại danh mục
                </label>
                <div className="grid grid-cols-2 gap-2.5">
                  <button
                    type="button"
                    onClick={() => setType("expense")}
                    className={`py-2.5 rounded-xl text-sm font-semibold border transition-colors cursor-pointer ${
                      type === "expense"
                        ? "bg-rose-500/10 border-rose-400/50 text-rose-700 dark:text-rose-300"
                        : "border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 hover:bg-zinc-50 dark:hover:bg-zinc-800"
                    }`}
                  >
                    Chi tiêu
                  </button>
                  <button
                    type="button"
                    onClick={() => setType("income")}
                    className={`py-2.5 rounded-xl text-sm font-semibold border transition-colors cursor-pointer ${
                      type === "income"
                        ? "bg-emerald-500/10 border-emerald-400/50 text-emerald-700 dark:text-emerald-300"
                        : "border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 hover:bg-zinc-50 dark:hover:bg-zinc-800"
                    }`}
                  >
                    Thu nhập
                  </button>
                </div>
                {editing && (
                  <p className="text-xs text-zinc-400 dark:text-zinc-500 mt-1.5">
                    Lưu ý: Chỉ đổi được loại khi danh mục chưa có giao dịch sử dụng.
                  </p>
                )}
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
                  disabled={saving}
                  className="rounded-xl bg-[#F5B800] hover:bg-[#EAB308] disabled:opacity-60 text-[#111318] font-bold px-4 py-2 text-sm cursor-pointer"
                >
                  {saving ? "Đang lưu..." : editing ? "Cập nhật" : "Tạo mới"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
