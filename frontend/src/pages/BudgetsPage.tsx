import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  OctagonAlert,
  Pencil,
  Plus,
  Target,
  Trash2,
  TrendingDown,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import { CategoryIcon } from "../components/CategoryIcon";
import { MoneyInput } from "../components/MoneyInput";
import { api } from "../lib/api";
import { extractErrorMessage, formatCurrency } from "../lib/format";
import type {
  BudgetAlertStatus,
  BudgetItem,
  Category,
  MonthlyBudgetListResponse,
} from "../types/api";

const QUICK_LIMIT_PRESETS = [
  "1000000",
  "2000000",
  "3000000",
  "5000000",
  "10000000",
];

function getAlertVisuals(status: BudgetAlertStatus) {
  switch (status) {
    case "exceeded":
      return {
        label: "Vượt hạn mức",
        badgeClass:
          "bg-rose-500/15 text-rose-700 dark:text-rose-300 border border-rose-400/30",
        barClass: "bg-rose-500",
        cardBorderClass:
          "border-rose-300 dark:border-rose-500/40 ring-1 ring-rose-500/10",
        textClass: "text-rose-600 dark:text-rose-400",
        Icon: OctagonAlert,
      };
    case "warning":
      return {
        label: "Sắp chạm trần (≥80%)",
        badgeClass:
          "bg-amber-500/15 text-amber-800 dark:text-amber-300 border border-amber-400/30",
        barClass: "bg-[#F5B800]",
        cardBorderClass: "border-amber-300/80 dark:border-amber-500/35",
        textClass: "text-amber-600 dark:text-amber-400",
        Icon: AlertTriangle,
      };
    default:
      return {
        label: "An toàn",
        badgeClass:
          "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-400/25",
        barClass: "bg-emerald-500",
        cardBorderClass: "border-zinc-200 dark:border-[#262A34]",
        textClass: "text-emerald-600 dark:text-emerald-400",
        Icon: CheckCircle2,
      };
  }
}

export function BudgetsPage() {
  const now = new Date();
  const currentYear = now.getFullYear();
  const currentMonth = now.getMonth() + 1;

  const [year, setYear] = useState(currentYear);
  const [month, setMonth] = useState(currentMonth);
  const [statusFilter, setStatusFilter] = useState<"all" | BudgetAlertStatus>("all");

  const [budgetData, setBudgetData] = useState<MonthlyBudgetListResponse>({
    year: currentYear,
    month: currentMonth,
    total_limit: "0.00",
    total_spent: "0.00",
    total_remaining: "0.00",
    overall_usage_percentage: "0.00",
    overall_alert_status: "safe",
    exceeded_count: 0,
    warning_count: 0,
    items: [],
  });
  const [expenseCategories, setExpenseCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Modal Tạo / Cập nhật Ngân sách (UC-29, UC-31)
  const [modalOpen, setModalOpen] = useState(false);
  const [editingBudget, setEditingBudget] = useState<BudgetItem | null>(null);
  const [selectedCategoryId, setSelectedCategoryId] = useState("");
  const [limitAmount, setLimitAmount] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Tạo nhanh danh mục Chi tiêu ngay trong Modal Ngân sách
  const [quickCatOpen, setQuickCatOpen] = useState(false);
  const [quickCatName, setQuickCatName] = useState("");
  const [creatingQuickCat, setCreatingQuickCat] = useState(false);

  const fetchExpenseCategories = useCallback(async () => {
    try {
      const res = await api.get<Category[]>("/categories", {
        params: { type: "expense" },
      });
      setExpenseCategories(res.data.filter((c) => c.type === "expense"));
    } catch {
      // Hiển thị lỗi ở luồng chính nếu mất kết nối
    }
  }, []);

  const fetchMonthlyBudgets = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.get<MonthlyBudgetListResponse>("/budgets", {
        params: { year, month },
      });
      setBudgetData(res.data);
    } catch (err) {
      setError(
        extractErrorMessage(err, "Không thể tải danh sách ngân sách tháng.")
      );
    } finally {
      setLoading(false);
    }
  }, [year, month]);

  useEffect(() => {
    void fetchExpenseCategories();
  }, [fetchExpenseCategories]);

  useEffect(() => {
    void fetchMonthlyBudgets();
  }, [fetchMonthlyBudgets]);

  const expenseCategoryMap = useMemo(
    () => new Map(expenseCategories.map((c) => [c.id, c])),
    [expenseCategories]
  );

  // Danh sách danh mục Chi tiêu chưa được đặt ngân sách trong tháng đang chọn
  const availableCategories = useMemo(() => {
    const budgetedIds = new Set(budgetData.items.map((b) => b.category_id));
    return expenseCategories.filter((c) => !budgetedIds.has(c.id));
  }, [expenseCategories, budgetData.items]);

  const filteredItems = useMemo(() => {
    if (statusFilter === "all") {
      return budgetData.items;
    }
    return budgetData.items.filter((item) => item.alert_status === statusFilter);
  }, [budgetData.items, statusFilter]);

  const safeCount = useMemo(
    () => budgetData.items.filter((i) => i.alert_status === "safe").length,
    [budgetData.items]
  );

  const stepMonth = (delta: -1 | 1) => {
    setSuccessMsg(null);
    let nextM = month + delta;
    let nextY = year;
    if (nextM < 1) {
      nextM = 12;
      nextY -= 1;
    } else if (nextM > 12) {
      nextM = 1;
      nextY += 1;
    }
    if (nextY >= 1900 && nextY <= 2100) {
      setMonth(nextM);
      setYear(nextY);
    }
  };

  const jumpToCurrentMonth = () => {
    setSuccessMsg(null);
    setMonth(currentMonth);
    setYear(currentYear);
  };

  const openCreateModal = () => {
    setEditingBudget(null);
    setSelectedCategoryId(
      availableCategories.length > 0 ? String(availableCategories[0].id) : ""
    );
    setLimitAmount("");
    setFormError(null);
    setQuickCatOpen(availableCategories.length === 0);
    setQuickCatName("");
    setModalOpen(true);
  };

  const openEditModal = (budget: BudgetItem) => {
    setEditingBudget(budget);
    setSelectedCategoryId(String(budget.category_id));
    const limNum = Number(budget.limit_amount);
    setLimitAmount(
      !Number.isNaN(limNum) && Number.isInteger(limNum)
        ? String(limNum)
        : budget.limit_amount
    );
    setFormError(null);
    setQuickCatOpen(false);
    setModalOpen(true);
  };

  const handleQuickCreateCategory = async () => {
    const trimmed = quickCatName.trim();
    if (!trimmed) {
      setFormError("Vui lòng nhập tên danh mục chi tiêu muốn tạo nhanh.");
      return;
    }
    setFormError(null);
    setCreatingQuickCat(true);
    try {
      const res = await api.post<Category>("/categories", {
        name: trimmed,
        type: "expense",
      });
      const newCat = res.data;
      setExpenseCategories((prev) => [...prev, newCat]);
      setSelectedCategoryId(String(newCat.id));
      setQuickCatName("");
      setQuickCatOpen(false);
    } catch (err) {
      setFormError(extractErrorMessage(err, "Không thể tạo nhanh danh mục."));
    } finally {
      setCreatingQuickCat(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSuccessMsg(null);

    if (!editingBudget && !selectedCategoryId) {
      setFormError("Vui lòng chọn hoặc tạo một danh mục chi tiêu.");
      return;
    }

    setSaving(true);
    try {
      if (editingBudget) {
        await api.patch(`/budgets/${editingBudget.id}`, {
          limit_amount: limitAmount.trim(),
        });
        setSuccessMsg(
          `Đã cập nhật hạn mức danh mục "${editingBudget.category_name}".`
        );
      } else {
        await api.post("/budgets", {
          category_id: Number(selectedCategoryId),
          year,
          month,
          limit_amount: limitAmount.trim(),
        });
        setSuccessMsg(`Đã thiết lập ngân sách mới cho Tháng ${month}/${year}.`);
      }
      setModalOpen(false);
      await fetchMonthlyBudgets();
    } catch (err) {
      setFormError(extractErrorMessage(err, "Lưu hạn mức ngân sách thất bại."));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (budget: BudgetItem) => {
    if (
      !window.confirm(
        `Xóa hạn mức ngân sách "${budget.category_name}" của Tháng ${month}/${year}? (Các giao dịch chi tiêu đã ghi nhận vẫn được giữ nguyên)`
      )
    ) {
      return;
    }
    setError(null);
    setSuccessMsg(null);
    try {
      await api.delete(`/budgets/${budget.id}`);
      setSuccessMsg(`Đã xóa hạn mức ngân sách "${budget.category_name}".`);
      await fetchMonthlyBudgets();
    } catch (err) {
      setError(extractErrorMessage(err, "Không thể xóa ngân sách."));
    }
  };

  const overallVisual = getAlertVisuals(budgetData.overall_alert_status);
  const isCurrentPeriod = year === currentYear && month === currentMonth;
  const totalRemainingNum = Number(budgetData.total_remaining);

  return (
    <div className="space-y-6">
      {/* Header + Bộ điều hướng Tháng/Năm */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-100">
            Ngân sách chi tiêu tháng
          </h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Đặt hạn mức cho từng danh mục chi tiêu và cảnh báo sớm khi chạm ngưỡng 80%
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="inline-flex items-center gap-1 rounded-xl bg-white dark:bg-[#181B22] border border-zinc-200 dark:border-[#262A34] p-1 shadow-2xs">
            <button
              type="button"
              onClick={() => stepMonth(-1)}
              title="Tháng trước"
              className="p-1.5 rounded-lg text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 cursor-pointer"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>

            <select
              value={month}
              onChange={(e) => {
                setSuccessMsg(null);
                setMonth(Number(e.target.value));
              }}
              className="bg-transparent px-2 py-1 text-xs font-bold text-zinc-800 dark:text-zinc-100 focus:outline-none cursor-pointer"
            >
              {Array.from({ length: 12 }, (_, idx) => idx + 1).map((m) => (
                <option
                  key={m}
                  value={m}
                  className="bg-white dark:bg-[#181B22] text-zinc-900 dark:text-zinc-100"
                >
                  Tháng {m}
                </option>
              ))}
            </select>

            <input
              type="number"
              min={1900}
              max={2100}
              value={year}
              onChange={(e) => {
                setSuccessMsg(null);
                setYear(Number(e.target.value) || currentYear);
              }}
              className="w-16 bg-transparent px-1 py-1 text-xs font-bold text-zinc-800 dark:text-zinc-100 text-center focus:outline-none"
            />

            <button
              type="button"
              onClick={() => stepMonth(1)}
              title="Tháng sau"
              className="p-1.5 rounded-lg text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 cursor-pointer"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>

          {!isCurrentPeriod && (
            <button
              type="button"
              onClick={jumpToCurrentMonth}
              className="px-3 py-2 rounded-xl bg-white dark:bg-[#181B22] border border-zinc-200 dark:border-[#262A34] text-xs font-semibold text-amber-600 dark:text-amber-400 hover:border-amber-400 cursor-pointer"
            >
              Tháng này
            </button>
          )}

          <button
            type="button"
            onClick={openCreateModal}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#F5B800] hover:bg-[#EAB308] text-[#111318] font-bold px-4 py-2.5 text-sm shadow-xs transition-colors cursor-pointer"
          >
            <Plus className="h-4 w-4" strokeWidth={2.5} />
            Đặt hạn mức mới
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

      {/* 3 Thẻ Tổng quan Ngân sách Tháng (UC-30) */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-amber-400/50 dark:border-amber-400/30 ring-1 ring-amber-400/15 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-zinc-600 dark:text-zinc-300">
              Tổng hạn mức Tháng {month}/{year}
            </span>
            <div className="h-9 w-9 rounded-xl bg-[#F5B800]/20 text-amber-700 dark:text-amber-300 flex items-center justify-center">
              <Target className="h-5 w-5" />
            </div>
          </div>
          <p className="text-2xl font-extrabold text-zinc-900 dark:text-amber-300">
            {loading ? "..." : formatCurrency(budgetData.total_limit)}
          </p>
          <p className="text-xs text-zinc-400 dark:text-zinc-500 mt-1">
            Trên {budgetData.items.length} danh mục chi tiêu được gắn trần
          </p>
        </div>

        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-5 shadow-xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-zinc-500 dark:text-zinc-400">
              Đã chi thực tế ({budgetData.overall_usage_percentage}%)
            </span>
            <div className="h-9 w-9 rounded-xl bg-rose-500/10 text-rose-600 dark:text-rose-400 flex items-center justify-center">
              <TrendingDown className="h-5 w-5" />
            </div>
          </div>
          <p className={`text-2xl font-bold ${overallVisual.textClass}`}>
            {loading ? "..." : formatCurrency(budgetData.total_spent)}
          </p>
          <div className="mt-2.5 h-2 w-full bg-zinc-100 dark:bg-zinc-800 rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full transition-all ${overallVisual.barClass}`}
              style={{
                width: `${Math.min(
                  100,
                  Number(budgetData.overall_usage_percentage)
                )}%`,
              }}
            />
          </div>
        </div>

        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-5 shadow-xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-zinc-500 dark:text-zinc-400">
              {totalRemainingNum < 0 ? "Tổng vượt ngân sách" : "Ngân sách còn dư"}
            </span>
            <div
              className={`h-9 w-9 rounded-xl flex items-center justify-center ${
                budgetData.exceeded_count > 0
                  ? "bg-rose-500/10 text-rose-600 dark:text-rose-400"
                  : budgetData.warning_count > 0
                  ? "bg-amber-500/15 text-amber-600 dark:text-amber-400"
                  : "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
              }`}
            >
              <overallVisual.Icon className="h-5 w-5" />
            </div>
          </div>
          <p
            className={`text-2xl font-bold ${
              totalRemainingNum < 0
                ? "text-rose-600 dark:text-rose-400"
                : "text-zinc-900 dark:text-zinc-100"
            }`}
          >
            {loading
              ? "..."
              : formatCurrency(Math.abs(totalRemainingNum))}
          </p>
          <p className="text-xs text-zinc-400 dark:text-zinc-500 mt-1">
            {budgetData.exceeded_count > 0 || budgetData.warning_count > 0
              ? `${budgetData.exceeded_count} mục vượt mức · ${budgetData.warning_count} mục sắp chạm trần`
              : "Tất cả danh mục đang trong ngưỡng an toàn"}
          </p>
        </div>
      </div>

      {/* Bộ lọc nhanh theo Mức độ cảnh báo & Danh sách Ngân sách */}
      <div className="space-y-4">
        {budgetData.items.length > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">
              Chi tiết hạn mức từng danh mục
            </h2>
            <div className="inline-flex flex-wrap rounded-xl bg-white dark:bg-[#181B22] border border-zinc-200 dark:border-[#262A34] p-1 gap-1">
              {(
                [
                  {
                    key: "all",
                    label: `Tất cả (${budgetData.items.length})`,
                  },
                  {
                    key: "exceeded",
                    label: `Vượt mức (${budgetData.exceeded_count})`,
                  },
                  {
                    key: "warning",
                    label: `Cảnh báo (${budgetData.warning_count})`,
                  },
                  {
                    key: "safe",
                    label: `An toàn (${safeCount})`,
                  },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => setStatusFilter(tab.key)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                    statusFilter === tab.key
                      ? "bg-[#F5B800] text-[#111318]"
                      : "text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>
        )}

        {loading ? (
          <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] py-16 text-center text-sm text-zinc-500 dark:text-zinc-400">
            Đang tính toán tiến độ ngân sách...
          </div>
        ) : budgetData.items.length === 0 ? (
          <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-dashed border-zinc-300 dark:border-zinc-700 py-14 px-4 text-center">
            <div className="mx-auto h-12 w-12 rounded-2xl bg-[#F5B800]/15 text-amber-600 dark:text-amber-400 flex items-center justify-center mb-3">
              <Target className="h-6 w-6" />
            </div>
            <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-100">
              Chưa có ngân sách nào cho Tháng {month}/{year}
            </p>
            <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1 max-w-md mx-auto">
              Hãy đặt hạn mức chi tiêu cho các nhóm như Ăn uống, Mua sắm, Giải trí để
              hệ thống tự động đối chiếu giao dịch thực tế và cảnh báo khi chạm 80%.
            </p>
            <button
              type="button"
              onClick={openCreateModal}
              className="mt-4 inline-flex items-center gap-2 rounded-xl bg-[#F5B800] hover:bg-[#EAB308] text-[#111318] font-bold px-4 py-2 text-xs cursor-pointer"
            >
              <Plus className="h-4 w-4" />
              Đặt hạn mức đầu tiên
            </button>
          </div>
        ) : filteredItems.length === 0 ? (
          <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-dashed border-zinc-300 dark:border-zinc-700 py-12 text-center text-sm text-zinc-500 dark:text-zinc-400">
            Không có danh mục nào ở mức cảnh báo đang lọc.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {filteredItems.map((item) => {
              const vis = getAlertVisuals(item.alert_status);
              const StatusIcon = vis.Icon;
              const pctNum = Number(item.usage_percentage);
              const remNum = Number(item.remaining_amount);

              return (
                <div
                  key={item.id}
                  className={`bg-white dark:bg-[#181B22] rounded-2xl border ${vis.cardBorderClass} p-5 shadow-xs flex flex-col justify-between gap-4`}
                >
                  <div>
                    <div className="flex items-start justify-between gap-2 mb-3">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <div className="h-9 w-9 rounded-xl bg-rose-500/10 text-rose-600 dark:text-rose-400 flex items-center justify-center shrink-0">
                          <CategoryIcon
                            icon={expenseCategoryMap.get(item.category_id)?.icon}
                            className="h-4 w-4"
                          />
                        </div>
                        <div className="min-w-0">
                          <h3 className="text-base font-bold text-zinc-900 dark:text-zinc-100 truncate">
                            {item.category_name}
                          </h3>
                          <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5">
                            Hạn mức:{" "}
                            <strong className="text-zinc-800 dark:text-zinc-200">
                              {formatCurrency(item.limit_amount)}
                            </strong>
                          </p>
                        </div>
                      </div>

                      <span
                        className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-bold shrink-0 ${vis.badgeClass}`}
                      >
                        <StatusIcon className="h-3.5 w-3.5" />
                        {vis.label}
                      </span>
                    </div>

                    {/* Thanh tiến độ có vạch mốc cảnh báo 80% */}
                    <div className="space-y-1.5">
                      <div className="flex items-baseline justify-between text-xs">
                        <span className="text-zinc-600 dark:text-zinc-300">
                          Đã chi:{" "}
                          <strong className={vis.textClass}>
                            {formatCurrency(item.spent_amount)}
                          </strong>
                        </span>
                        <span className={`font-extrabold ${vis.textClass}`}>
                          {item.usage_percentage}%
                        </span>
                      </div>

                      <div className="relative h-2.5 w-full bg-zinc-100 dark:bg-zinc-800 rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all ${vis.barClass}`}
                          style={{ width: `${Math.min(100, pctNum)}%` }}
                        />
                        {/* Vạch mốc cảnh báo 80% */}
                        <div
                          title="Ngưỡng cảnh báo 80%"
                          className="absolute top-0 bottom-0 w-0.5 bg-zinc-400/60 dark:bg-zinc-500/70"
                          style={{ left: "80%" }}
                        />
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-3 border-t border-zinc-100 dark:border-zinc-800/80 text-xs">
                    {remNum >= 0 ? (
                      <span className="text-zinc-500 dark:text-zinc-400">
                        Còn được chi:{" "}
                        <strong className="text-emerald-600 dark:text-emerald-400">
                          {formatCurrency(remNum)}
                        </strong>
                      </span>
                    ) : (
                      <span className="text-rose-600 dark:text-rose-400 font-semibold">
                        Đã vượt quá: {formatCurrency(Math.abs(remNum))}
                      </span>
                    )}

                    <div className="inline-flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => openEditModal(item)}
                        title="Điều chỉnh hạn mức"
                        className="p-1.5 rounded-lg text-zinc-500 dark:text-zinc-400 hover:text-amber-600 dark:hover:text-amber-400 hover:bg-amber-500/10 cursor-pointer"
                      >
                        <Pencil className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDelete(item)}
                        title="Xóa hạn mức này"
                        className="p-1.5 rounded-lg text-zinc-500 dark:text-zinc-400 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-rose-500/10 cursor-pointer"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Modal Đặt hạn mức mới / Điều chỉnh hạn mức (UC-29, UC-31) */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[1px] flex items-center justify-center p-4">
          <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] shadow-xl w-full max-w-md p-6">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">
                  {editingBudget
                    ? "Điều chỉnh hạn mức ngân sách"
                    : `Đặt ngân sách Tháng ${month}/${year}`}
                </h3>
                <p className="text-xs text-zinc-500 dark:text-zinc-400">
                  Áp dụng riêng cho các danh mục thuộc nhóm Chi tiêu
                </p>
              </div>
              <button
                type="button"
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
              {editingBudget ? (
                <div className="rounded-xl bg-zinc-100 dark:bg-[#12141A] border border-zinc-200 dark:border-zinc-800 px-3.5 py-3 text-sm">
                  <p className="text-xs text-zinc-500 dark:text-zinc-400">
                    Danh mục & Kỳ áp dụng
                  </p>
                  <p className="font-bold text-zinc-900 dark:text-zinc-100 mt-0.5">
                    {editingBudget.category_name} · Tháng {editingBudget.month}/
                    {editingBudget.year}
                  </p>
                  <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
                    Đã chi thực tế trong tháng:{" "}
                    <strong className="text-rose-600 dark:text-rose-400">
                      {formatCurrency(editingBudget.spent_amount)}
                    </strong>
                  </p>
                </div>
              ) : (
                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300">
                      Danh mục Chi tiêu
                    </label>
                    <button
                      type="button"
                      onClick={() => setQuickCatOpen((v) => !v)}
                      className="text-xs font-bold text-amber-600 hover:text-amber-700 dark:text-amber-400 dark:hover:text-amber-300 cursor-pointer"
                    >
                      {quickCatOpen ? "Đóng tạo nhanh" : "+ Tạo danh mục chi tiêu"}
                    </button>
                  </div>

                  {quickCatOpen && (
                    <div className="mb-2.5 flex items-center gap-2 rounded-xl bg-amber-500/10 border border-amber-400/30 p-2.5">
                      <input
                        type="text"
                        maxLength={100}
                        value={quickCatName}
                        onChange={(e) => setQuickCatName(e.target.value)}
                        placeholder="Tên danh mục chi tiêu mới..."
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

                  {availableCategories.length === 0 ? (
                    <p className="text-xs text-amber-700 dark:text-amber-300 bg-amber-500/10 border border-amber-400/30 rounded-xl px-3 py-2.5">
                      {expenseCategories.length === 0 ? (
                        <>
                          Bạn chưa có danh mục Chi tiêu nào. Hãy tạo nhanh ở ô bên trên
                          hoặc vào trang{" "}
                          <Link to="/categories" className="underline font-semibold">
                            Danh mục
                          </Link>
                          .
                        </>
                      ) : (
                        <>
                          Tất cả danh mục Chi tiêu hiện có đều đã được đặt ngân sách cho
                          Tháng {month}/{year}. Bạn có thể tạo thêm danh mục mới hoặc bấm
                          cây bút chỉnh sửa trên thẻ bên ngoài.
                        </>
                      )}
                    </p>
                  ) : (
                    <select
                      required
                      value={selectedCategoryId}
                      onChange={(e) => setSelectedCategoryId(e.target.value)}
                      className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none"
                    >
                      {availableCategories.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.name}
                        </option>
                      ))}
                    </select>
                  )}
                </div>
              )}

              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Số tiền hạn mức tháng (VNĐ)
                </label>
                <MoneyInput
                  required
                  value={limitAmount}
                  onValueChange={setLimitAmount}
                  placeholder="Ví dụ: 3 000 000"
                  className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none focus:ring-2 focus:ring-amber-500/20"
                />

                <div className="flex flex-wrap gap-1.5 mt-2">
                  {QUICK_LIMIT_PRESETS.map((preset) => (
                    <button
                      key={preset}
                      type="button"
                      onClick={() => setLimitAmount(preset)}
                      className="px-2.5 py-1 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-[#F5B800] hover:text-[#111318] text-[11px] font-semibold text-zinc-600 dark:text-zinc-300 transition-colors cursor-pointer"
                    >
                      {formatCurrency(preset)}
                    </button>
                  ))}
                </div>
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
                  disabled={
                    saving || (!editingBudget && availableCategories.length === 0)
                  }
                  className="rounded-xl bg-[#F5B800] hover:bg-[#EAB308] disabled:opacity-60 text-[#111318] font-bold px-4 py-2 text-sm cursor-pointer"
                >
                  {saving
                    ? "Đang lưu..."
                    : editingBudget
                    ? "Lưu hạn mức"
                    : "Thiết lập"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
