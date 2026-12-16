import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Pencil, Plus, Trash2, TrendingDown, TrendingUp, X } from "lucide-react";
import { api } from "../lib/api";
import { extractErrorMessage, formatDate } from "../lib/format";
import type { Category, TransactionType } from "../types/api";

export function CategoriesPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs flex flex-col">
        <div className="flex items-center justify-between gap-3 mb-5">
          <div className="flex items-center gap-2.5">
            <div
              className={`h-9 w-9 rounded-xl flex items-center justify-center ${
                isExpense
                  ? "bg-rose-50 text-rose-600"
                  : "bg-emerald-50 text-emerald-600"
              }`}
            >
              {isExpense ? (
                <TrendingDown className="h-5 w-5" />
              ) : (
                <TrendingUp className="h-5 w-5" />
              )}
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">{title}</h2>
              <p className="text-xs text-slate-500">{subtitle}</p>
            </div>
          </div>

          <button
            onClick={() => openCreateModal(sectionType)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-800 font-medium px-3 py-1.5 text-xs transition-colors cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            Thêm
          </button>
        </div>

        {items.length === 0 ? (
          <div className="py-10 text-center text-sm text-slate-400 border border-dashed border-slate-200 rounded-xl">
            Chưa có danh mục nào
          </div>
        ) : (
          <ul className="divide-y divide-slate-100">
            {items.map((cat) => (
              <li
                key={cat.id}
                className="py-3 flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <p className="text-sm font-medium text-slate-900 truncate">
                    {cat.name}
                  </p>
                  <p className="text-xs text-slate-400">
                    Tạo ngày {formatDate(cat.created_at)}
                  </p>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <button
                    onClick={() => openEditModal(cat)}
                    title="Chỉnh sửa"
                    className="p-2 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50 transition-colors cursor-pointer"
                  >
                    <Pencil className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => handleDelete(cat)}
                    title="Xóa"
                    className="p-2 rounded-lg text-slate-500 hover:text-rose-600 hover:bg-rose-50 transition-colors cursor-pointer"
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
          <h1 className="text-2xl font-bold text-slate-900">Danh mục thu chi</h1>
          <p className="text-sm text-slate-500 mt-1">
            Tổ chức các danh mục thu nhập và chi tiêu của riêng bạn
          </p>
        </div>
        <button
          onClick={() => openCreateModal("expense")}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold px-4 py-2.5 text-sm shadow-xs transition-colors cursor-pointer"
        >
          <Plus className="h-4 w-4" />
          Tạo danh mục mới
        </button>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-16 text-center text-sm text-slate-500">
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
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xl w-full max-w-md p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-bold text-slate-900">
                {editing ? "Cập nhật danh mục" : "Tạo danh mục mới"}
              </h3>
              <button
                onClick={() => setModalOpen(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {formError && (
              <div className="mb-4 rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-sm text-rose-700">
                {formError}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1.5">
                  Tên danh mục
                </label>
                <input
                  type="text"
                  required
                  maxLength={100}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Ví dụ: Ăn uống, Lương tháng..."
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1.5">
                  Loại danh mục
                </label>
                <div className="grid grid-cols-2 gap-2.5">
                  <button
                    type="button"
                    onClick={() => setType("expense")}
                    className={`py-2.5 rounded-xl text-sm font-semibold border transition-colors cursor-pointer ${
                      type === "expense"
                        ? "bg-rose-50 border-rose-300 text-rose-700"
                        : "border-slate-200 text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    Chi tiêu
                  </button>
                  <button
                    type="button"
                    onClick={() => setType("income")}
                    className={`py-2.5 rounded-xl text-sm font-semibold border transition-colors cursor-pointer ${
                      type === "income"
                        ? "bg-emerald-50 border-emerald-300 text-emerald-700"
                        : "border-slate-200 text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    Thu nhập
                  </button>
                </div>
                {editing && (
                  <p className="text-xs text-slate-400 mt-1.5">
                    Lưu ý: Chỉ đổi được loại khi danh mục chưa có giao dịch sử dụng.
                  </p>
                )}
              </div>

              <div className="flex justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white font-semibold px-4 py-2 text-sm cursor-pointer"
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
