import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  CalendarClock,
  Clock,
  PauseCircle,
  Pencil,
  Play,
  Plus,
  Repeat,
  Trash2,
  Wallet,
  X,
  Zap,
} from "lucide-react";
import { Link } from "react-router-dom";
import { MoneyInput } from "../components/MoneyInput";
import { api } from "../lib/api";
import {
  extractErrorMessage,
  formatCurrency,
  formatDate,
  todayIsoDate,
} from "../lib/format";
import type {
  Category,
  RecurringFrequency,
  RecurringListResponse,
  RecurringProcessResponse,
  RecurringRule,
  TransactionType,
  WalletItem,
  WalletListResponse,
} from "../types/api";

const FREQUENCY_LABELS: Record<RecurringFrequency, string> = {
  daily: "Hằng ngày",
  weekly: "Hằng tuần",
  monthly: "Hằng tháng",
  yearly: "Hằng năm",
};

type StatusTab = "all" | "active" | "paused" | "due";

export function RecurringPage() {
  const todayIso = todayIsoDate();

  const [rulesData, setRulesData] = useState<RecurringListResponse>({
    total: 0,
    active_count: 0,
    due_count: 0,
    items: [],
  });
  const [categories, setCategories] = useState<Category[]>([]);
  const [wallets, setWallets] = useState<WalletItem[]>([]);

  // Bộ lọc (UC-34)
  const [statusTab, setStatusTab] = useState<StatusTab>("all");
  const [filterType, setFilterType] = useState<"" | TransactionType>("");
  const [filterFreq, setFilterFreq] = useState<"" | RecurringFrequency>("");

  const [loading, setLoading] = useState(true);
  const [processingDue, setProcessingDue] = useState(false);
  const [togglingId, setTogglingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Modal Tạo / Sửa mẫu định kỳ (UC-33, UC-35)
  const [modalOpen, setModalOpen] = useState(false);
  const [editingRule, setEditingRule] = useState<RecurringRule | null>(null);
  const [txType, setTxType] = useState<TransactionType>("expense");
  const [categoryId, setCategoryId] = useState("");
  const [walletId, setWalletId] = useState("");
  const [amount, setAmount] = useState("");
  const [frequency, setFrequency] = useState<RecurringFrequency>("monthly");
  const [scheduleDate, setScheduleDate] = useState(todayIso);
  const [endDate, setEndDate] = useState("");
  const [description, setDescription] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Tạo nhanh danh mục trong Modal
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

  const walletMap = useMemo(() => {
    const map = new Map<number, WalletItem>();
    for (const w of wallets) {
      map.set(w.id, w);
    }
    return map;
  }, [wallets]);

  const activeWallets = useMemo(
    () => wallets.filter((w) => !w.is_archived),
    [wallets]
  );

  const fetchLookups = useCallback(async () => {
    try {
      const [catRes, walRes] = await Promise.all([
        api.get<Category[]>("/categories"),
        api.get<WalletListResponse>("/wallets", {
          params: { include_archived: true },
        }),
      ]);
      setCategories(catRes.data);
      setWallets(walRes.data.items);
    } catch {
      // Lỗi kết nối sẽ hiển thị ở luồng tải danh sách chính
    }
  }, []);

  const fetchRecurringRules = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | boolean> = {};
      if (statusTab === "active") params.is_active = true;
      if (statusTab === "paused") params.is_active = false;
      if (statusTab === "due") params.due_only = true;
      if (filterType) params.type = filterType;
      if (filterFreq) params.frequency = filterFreq;

      const res = await api.get<RecurringListResponse>("/recurring", { params });
      setRulesData(res.data);
    } catch (err) {
      setError(
        extractErrorMessage(err, "Không thể tải danh sách giao dịch định kỳ.")
      );
    } finally {
      setLoading(false);
    }
  }, [statusTab, filterType, filterFreq]);

  useEffect(() => {
    void fetchLookups();
  }, [fetchLookups]);

  useEffect(() => {
    void fetchRecurringRules();
  }, [fetchRecurringRules]);

  // Thực thi tự động toàn bộ các lịch đã đến hạn (UC-36)
  const handleProcessDueRules = async () => {
    setError(null);
    setSuccessMsg(null);
    setProcessingDue(true);
    try {
      const res = await api.post<RecurringProcessResponse>("/recurring/process");
      const {
        processed_rules_count,
        generated_transactions_count,
        deactivated_rules_count,
      } = res.data;

      if (generated_transactions_count === 0) {
        setSuccessMsg(
          "Hiện không có mẫu giao dịch định kỳ nào đến hạn cần sinh giao dịch hôm nay."
        );
      } else {
        const expiredNote =
          deactivated_rules_count > 0
            ? ` (${deactivated_rules_count} mẫu đã tự tắt do chạm ngày kết thúc)`
            : "";
        setSuccessMsg(
          `Đã thực thi ${processed_rules_count} lịch đến hạn, tự động sinh ${generated_transactions_count} giao dịch thực tế và cập nhật số dư ví!${expiredNote}`
        );
      }
      await Promise.all([fetchRecurringRules(), fetchLookups()]);
    } catch (err) {
      setError(
        extractErrorMessage(err, "Không thể thực thi các lịch định kỳ đến hạn.")
      );
    } finally {
      setProcessingDue(false);
    }
  };

  // Gạt công tắc Bật / Tắt nhanh 1 chạm (UC-35)
  const handleToggleRule = async (rule: RecurringRule) => {
    setError(null);
    setSuccessMsg(null);
    setTogglingId(rule.id);
    try {
      const res = await api.post<RecurringRule>(`/recurring/${rule.id}/toggle`);
      const updated = res.data;
      setSuccessMsg(
        updated.is_active
          ? `Đã kích hoạt lại lịch định kỳ (kỳ chạy tiếp theo: ${formatDate(
              updated.next_run_date
            )}).`
          : "Đã tạm dừng lịch định kỳ."
      );
      await fetchRecurringRules();
    } catch (err) {
      setError(
        extractErrorMessage(
          err,
          "Không thể bật/tắt lịch định kỳ (kiểm tra lại ngày kết thúc nếu lịch đã hết hạn)."
        )
      );
    } finally {
      setTogglingId(null);
    }
  };

  const handleDeleteRule = async (rule: RecurringRule) => {
    const catName = categoryMap.get(rule.category_id)?.name || "mẫu này";
    if (
      !window.confirm(
        `Xóa vĩnh viễn lịch định kỳ "${
          rule.description || catName
        }"? (Các giao dịch thực tế đã từng sinh ra trong quá khứ vẫn được giữ nguyên 100%)`
      )
    ) {
      return;
    }
    setError(null);
    setSuccessMsg(null);
    try {
      await api.delete(`/recurring/${rule.id}`);
      setSuccessMsg("Đã xóa mẫu giao dịch định kỳ (bảo toàn lịch sử giao dịch cũ).");
      await fetchRecurringRules();
    } catch (err) {
      setError(extractErrorMessage(err, "Không thể xóa mẫu giao dịch định kỳ."));
    }
  };

  const matchingModalCategories = useMemo(
    () => categories.filter((c) => c.type === txType),
    [categories, txType]
  );

  const modalSelectableWallets = useMemo(() => {
    if (!editingRule?.wallet_id) {
      return activeWallets;
    }
    const currentW = walletMap.get(editingRule.wallet_id);
    if (currentW && currentW.is_archived) {
      return [...activeWallets, currentW];
    }
    return activeWallets;
  }, [activeWallets, editingRule, walletMap]);

  const handleModalTypeChange = (nextType: TransactionType) => {
    setTxType(nextType);
    const firstMatch = categories.find((c) => c.type === nextType);
    setCategoryId(firstMatch ? String(firstMatch.id) : "");
  };

  const openCreateModal = () => {
    setEditingRule(null);
    const defaultType: TransactionType = "expense";
    const firstExp = categories.find((c) => c.type === defaultType);
    const fallbackCat = firstExp || categories[0];
    const resolvedType = fallbackCat ? fallbackCat.type : defaultType;

    setTxType(resolvedType);
    setCategoryId(fallbackCat ? String(fallbackCat.id) : "");
    setWalletId(activeWallets.length > 0 ? String(activeWallets[0].id) : "");
    setAmount("");
    setFrequency("monthly");
    setScheduleDate(todayIso);
    setEndDate("");
    setDescription("");
    setFormError(null);
    setQuickCatOpen(!fallbackCat);
    setQuickCatName("");
    setModalOpen(true);
  };

  const openEditModal = (rule: RecurringRule) => {
    setEditingRule(rule);
    setTxType(rule.type);
    setCategoryId(String(rule.category_id));
    setWalletId(rule.wallet_id ? String(rule.wallet_id) : "");
    const amtNum = Number(rule.amount);
    setAmount(
      !Number.isNaN(amtNum) && Number.isInteger(amtNum)
        ? String(amtNum)
        : rule.amount
    );
    setFrequency(rule.frequency);
    setScheduleDate(rule.next_run_date);
    setEndDate(rule.end_date || "");
    setDescription(rule.description || "");
    setFormError(null);
    setQuickCatOpen(false);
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

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!categoryId) {
      setFormError("Vui lòng chọn hoặc tạo một danh mục phù hợp.");
      return;
    }
    setFormError(null);
    setSuccessMsg(null);
    setSaving(true);
    try {
      if (editingRule) {
        await api.patch(`/recurring/${editingRule.id}`, {
          category_id: Number(categoryId),
          wallet_id: walletId ? Number(walletId) : null,
          amount: amount.trim(),
          type: txType,
          description: description.trim() ? description.trim() : null,
          frequency,
          next_run_date: scheduleDate,
          end_date: endDate ? endDate : null,
        });
        setSuccessMsg("Đã cập nhật cấu hình lịch giao dịch định kỳ.");
      } else {
        await api.post("/recurring", {
          category_id: Number(categoryId),
          wallet_id: walletId ? Number(walletId) : null,
          amount: amount.trim(),
          type: txType,
          description: description.trim() ? description.trim() : null,
          frequency,
          start_date: scheduleDate,
          end_date: endDate ? endDate : null,
        });
        setSuccessMsg(
          scheduleDate <= todayIso
            ? 'Đã tạo mẫu định kỳ mới! Lịch này đã đến hạn — bạn có thể bấm "Thực thi lịch đến hạn" để sinh giao dịch ngay.'
            : "Đã thiết lập mẫu giao dịch định kỳ mới."
        );
      }
      setModalOpen(false);
      await fetchRecurringRules();
    } catch (err) {
      setFormError(
        extractErrorMessage(err, "Lưu mẫu giao dịch định kỳ thất bại.")
      );
    } finally {
      setSaving(false);
    }
  };

  const pausedCount = Math.max(0, rulesData.total - rulesData.active_count);

  return (
    <div className="space-y-6">
      {/* Header & Cụm nút thao tác */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-100">
            Giao dịch định kỳ tự động
          </h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Tự động hóa tiền thuê nhà, hóa đơn dịch vụ hàng tháng hoặc lương cố định
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={handleProcessDueRules}
            disabled={processingDue}
            className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold border shadow-xs transition-colors cursor-pointer disabled:opacity-50 ${
              rulesData.due_count > 0
                ? "bg-[#121418] hover:bg-zinc-800 text-amber-400 border-amber-400/60 ring-2 ring-amber-400/20"
                : "bg-[#121418] hover:bg-zinc-800 dark:bg-[#181B22] dark:hover:bg-zinc-800 text-zinc-200 border-zinc-800 dark:border-[#262A34]"
            }`}
          >
            {rulesData.due_count > 0 ? (
              <Zap className="h-4 w-4 text-amber-400" />
            ) : (
              <Play className="h-4 w-4 text-amber-400" />
            )}
            <span>
              {processingDue
                ? "Đang thực thi..."
                : rulesData.due_count > 0
                ? `Thực thi lịch đến hạn (${rulesData.due_count})`
                : "Thực thi lịch đến hạn"}
            </span>
          </button>

          <button
            type="button"
            onClick={openCreateModal}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#F5B800] hover:bg-[#EAB308] text-[#111318] font-bold px-4 py-2.5 text-sm shadow-xs transition-colors cursor-pointer"
          >
            <Plus className="h-4 w-4" strokeWidth={2.5} />
            Tạo lịch định kỳ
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

      {/* 3 Thẻ Chỉ số Tổng quan Định kỳ (UC-34) */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-amber-400/50 dark:border-amber-400/30 ring-1 ring-amber-400/15 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-zinc-600 dark:text-zinc-300">
              Lịch đang hoạt động
            </span>
            <div className="h-9 w-9 rounded-xl bg-[#F5B800]/20 text-amber-700 dark:text-amber-300 flex items-center justify-center">
              <Repeat className="h-5 w-5" />
            </div>
          </div>
          <p className="text-2xl font-extrabold text-zinc-900 dark:text-amber-300">
            {loading ? "..." : `${rulesData.active_count} mẫu đang bật`}
          </p>
          <p className="text-xs text-zinc-400 dark:text-zinc-500 mt-1">
            Trên tổng số {rulesData.total} mẫu giao dịch định kỳ
          </p>
        </div>

        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-5 shadow-xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-zinc-500 dark:text-zinc-400">
              Đến hạn cần chạy hôm nay
            </span>
            <div
              className={`h-9 w-9 rounded-xl flex items-center justify-center ${
                rulesData.due_count > 0
                  ? "bg-amber-500/15 text-amber-600 dark:text-amber-400"
                  : "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
              }`}
            >
              <CalendarClock className="h-5 w-5" />
            </div>
          </div>
          <p
            className={`text-2xl font-bold ${
              rulesData.due_count > 0
                ? "text-amber-600 dark:text-amber-400"
                : "text-emerald-600 dark:text-emerald-400"
            }`}
          >
            {loading
              ? "..."
              : rulesData.due_count > 0
              ? `${rulesData.due_count} mẫu chờ chạy`
              : "Đã đồng bộ đủ"}
          </p>
          <p className="text-xs text-zinc-400 dark:text-zinc-500 mt-1">
            Cơ chế Idempotent không bao giờ sinh trùng giao dịch
          </p>
        </div>

        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-5 shadow-xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-zinc-500 dark:text-zinc-400">
              Đang tạm dừng / Đã kết thúc
            </span>
            <div className="h-9 w-9 rounded-xl bg-zinc-500/10 text-zinc-600 dark:text-zinc-400 flex items-center justify-center">
              <PauseCircle className="h-5 w-5" />
            </div>
          </div>
          <p className="text-2xl font-bold text-zinc-900 dark:text-zinc-100">
            {loading ? "..." : `${pausedCount} mẫu tạm dừng`}
          </p>
          <p className="text-xs text-zinc-400 dark:text-zinc-500 mt-1">
            Có thể gạt công tắc kích hoạt lại bất cứ lúc nào
          </p>
        </div>
      </div>

      {/* Thanh Bộ lọc Trạng thái / Loại / Chu kỳ (UC-34) */}
      <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-4 shadow-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div className="inline-flex flex-wrap rounded-xl bg-zinc-100 dark:bg-[#12141A] p-1 gap-1">
          {(
            [
              { key: "all", label: "Tất cả" },
              { key: "active", label: "Đang bật" },
              { key: "due", label: "Đến hạn" },
              { key: "paused", label: "Tạm dừng" },
            ] as const
          ).map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={() => setStatusTab(tab.key)}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                statusTab === tab.key
                  ? "bg-[#F5B800] text-[#111318]"
                  : "text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={filterType}
            onChange={(e) => setFilterType(e.target.value as "" | TransactionType)}
            className="rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-800 dark:text-zinc-200 px-3 py-1.5 text-xs font-medium focus:border-amber-500 focus:outline-none"
          >
            <option value="">Tất cả loại</option>
            <option value="expense">Chi tiêu định kỳ</option>
            <option value="income">Thu nhập định kỳ</option>
          </select>

          <select
            value={filterFreq}
            onChange={(e) =>
              setFilterFreq(e.target.value as "" | RecurringFrequency)
            }
            className="rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-800 dark:text-zinc-200 px-3 py-1.5 text-xs font-medium focus:border-amber-500 focus:outline-none"
          >
            <option value="">Mọi chu kỳ</option>
            {(Object.keys(FREQUENCY_LABELS) as RecurringFrequency[]).map((f) => (
              <option key={f} value={f}>
                {FREQUENCY_LABELS[f]}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Danh sách Thẻ Mẫu Định kỳ (UC-34, UC-35) */}
      {loading ? (
        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] py-16 text-center text-sm text-zinc-500 dark:text-zinc-400">
          Đang tải danh sách lịch định kỳ...
        </div>
      ) : rulesData.items.length === 0 ? (
        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-dashed border-zinc-300 dark:border-zinc-700 py-14 px-4 text-center">
          <div className="mx-auto h-12 w-12 rounded-2xl bg-[#F5B800]/15 text-amber-600 dark:text-amber-400 flex items-center justify-center mb-3">
            <Repeat className="h-6 w-6" />
          </div>
          <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-100">
            Chưa có mẫu giao dịch định kỳ nào phù hợp
          </p>
          <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1 max-w-md mx-auto">
            Thiết lập sẵn tiền trọ, Internet, Netflix hoặc Lương tháng để LYM tự động
            ghi sổ và đồng bộ số dư ví đúng hẹn mà không cần nhập tay lặp lại.
          </p>
          <button
            type="button"
            onClick={openCreateModal}
            className="mt-4 inline-flex items-center gap-2 rounded-xl bg-[#F5B800] hover:bg-[#EAB308] text-[#111318] font-bold px-4 py-2 text-xs cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            Thiết lập lịch đầu tiên
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {rulesData.items.map((rule) => {
            const cat = categoryMap.get(rule.category_id);
            const linkedWallet = rule.wallet_id
              ? walletMap.get(rule.wallet_id)
              : undefined;
            const isIncome = rule.type === "income";
            const isDue = rule.is_active && rule.next_run_date <= todayIso;
            const isToggling = togglingId === rule.id;

            return (
              <div
                key={rule.id}
                className={`bg-white dark:bg-[#181B22] rounded-2xl border p-5 shadow-xs flex flex-col justify-between gap-4 transition-opacity ${
                  !rule.is_active
                    ? "border-zinc-200 dark:border-[#262A34] opacity-70"
                    : isDue
                    ? "border-amber-400 dark:border-amber-400/60 ring-1 ring-amber-400/20"
                    : "border-zinc-200 dark:border-[#262A34]"
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-3 mb-3">
                    <div className="flex flex-wrap items-center gap-1.5 min-w-0">
                      <span
                        className={`px-2.5 py-1 rounded-lg text-xs font-bold ${
                          isIncome
                            ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                            : "bg-rose-500/10 text-rose-700 dark:text-rose-300"
                        }`}
                      >
                        {cat ? cat.name : `Danh mục #${rule.category_id}`}
                      </span>

                      <span className="px-2.5 py-1 rounded-lg bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 text-xs font-semibold">
                        {FREQUENCY_LABELS[rule.frequency]}
                      </span>

                      {isDue && (
                        <span className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-[#F5B800]/20 text-amber-800 dark:text-amber-300 text-[11px] font-extrabold">
                          <Clock className="h-3 w-3" />
                          Đến hạn
                        </span>
                      )}
                    </div>

                    {/* Công tắc gạt Toggle Bật / Tắt 1 chạm (UC-35) */}
                    <button
                      type="button"
                      disabled={isToggling}
                      onClick={() => handleToggleRule(rule)}
                      title={
                        rule.is_active
                          ? "Đang bật — bấm để tạm dừng"
                          : "Đang tạm dừng — bấm để kích hoạt lại"
                      }
                      className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors cursor-pointer disabled:opacity-50 ${
                        rule.is_active
                          ? "bg-[#F5B800]"
                          : "bg-zinc-300 dark:bg-zinc-700"
                      }`}
                    >
                      <span
                        className={`inline-block h-4 w-4 transform rounded-full transition-transform ${
                          rule.is_active
                            ? "translate-x-6 bg-[#111318]"
                            : "translate-x-1 bg-white"
                        }`}
                      />
                    </button>
                  </div>

                  <div className="flex items-baseline justify-between gap-3 mb-2">
                    <h3 className="text-base font-bold text-zinc-900 dark:text-zinc-100 truncate">
                      {rule.description ||
                        (cat ? cat.name : `Mẫu định kỳ #${rule.id}`)}
                    </h3>
                    <span
                      className={`text-lg font-extrabold whitespace-nowrap ${
                        isIncome
                          ? "text-emerald-600 dark:text-emerald-400"
                          : "text-rose-600 dark:text-rose-400"
                      }`}
                    >
                      {isIncome ? "+" : "-"}
                      {formatCurrency(rule.amount)}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-zinc-500 dark:text-zinc-400">
                    <span className="inline-flex items-center gap-1.5">
                      <Wallet className="h-3.5 w-3.5 text-zinc-400" />
                      {linkedWallet ? (
                        <strong className="text-zinc-700 dark:text-zinc-200">
                          {linkedWallet.name}
                        </strong>
                      ) : (
                        "Không gắn ví"
                      )}
                    </span>
                    {rule.end_date && (
                      <span>Kết thúc: {formatDate(rule.end_date)}</span>
                    )}
                  </div>
                </div>

                <div className="flex items-center justify-between pt-3 border-t border-zinc-100 dark:border-zinc-800/80 text-xs">
                  <div className="space-y-0.5">
                    <p
                      className={
                        isDue
                          ? "font-bold text-amber-700 dark:text-amber-300"
                          : "text-zinc-600 dark:text-zinc-300"
                      }
                    >
                      Kỳ kế tiếp:{" "}
                      <strong>{formatDate(rule.next_run_date)}</strong>
                    </p>
                    <p className="text-[11px] text-zinc-400 dark:text-zinc-500">
                      {rule.last_run_date
                        ? `Chạy gần nhất: ${formatDate(rule.last_run_date)}`
                        : `Bắt đầu từ: ${formatDate(rule.start_date)}`}
                    </p>
                  </div>

                  <div className="inline-flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => openEditModal(rule)}
                      title="Chỉnh sửa lịch định kỳ"
                      className="p-1.5 rounded-lg text-zinc-500 dark:text-zinc-400 hover:text-amber-600 dark:hover:text-amber-400 hover:bg-amber-500/10 cursor-pointer"
                    >
                      <Pencil className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDeleteRule(rule)}
                      title="Xóa mẫu định kỳ"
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

      {/* Modal Tạo / Cập nhật Mẫu Định kỳ (UC-33, UC-35) */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[1px] flex items-center justify-center p-4">
          <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] shadow-xl w-full max-w-lg p-6 max-h-[92vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">
                  {editingRule
                    ? "Cập nhật lịch giao dịch định kỳ"
                    : "Thiết lập lịch giao dịch định kỳ"}
                </h3>
                <p className="text-xs text-zinc-500 dark:text-zinc-400">
                  Tự động sinh giao dịch thu/chi theo đúng chu kỳ bạn chọn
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
              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Loại giao dịch định kỳ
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
                    Chi tiêu định kỳ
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
                    Thu nhập định kỳ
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
                    Chưa có danh mục loại{" "}
                    <strong>{txType === "income" ? "Thu nhập" : "Chi tiêu"}</strong>.
                    Hãy tạo nhanh ở trên hoặc vào mục{" "}
                    <Link to="/categories" className="underline font-semibold">
                      Danh mục
                    </Link>
                    .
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
                    Số tiền mỗi kỳ (VNĐ)
                  </label>
                  <MoneyInput
                    required
                    value={amount}
                    onValueChange={setAmount}
                    placeholder="3 500 000"
                    className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                    Ví tiền mặc định
                  </label>
                  <select
                    value={walletId}
                    onChange={(e) => setWalletId(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 px-3.5 py-2.5 text-sm bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 focus:border-amber-500 focus:outline-none"
                  >
                    <option value="">-- Không gắn ví --</option>
                    {modalSelectableWallets.map((w) => (
                      <option key={w.id} value={w.id}>
                        {w.name} ({formatCurrency(w.current_balance)})
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Chu kỳ lặp lại
                </label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  {(Object.keys(FREQUENCY_LABELS) as RecurringFrequency[]).map(
                    (fKey) => (
                      <button
                        key={fKey}
                        type="button"
                        onClick={() => setFrequency(fKey)}
                        className={`py-2 px-2.5 rounded-xl text-xs font-bold border transition-colors cursor-pointer ${
                          frequency === fKey
                            ? "bg-[#F5B800]/15 border-[#F5B800] text-amber-800 dark:text-amber-300"
                            : "border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 hover:bg-zinc-50 dark:hover:bg-zinc-800"
                        }`}
                      >
                        {FREQUENCY_LABELS[fKey]}
                      </button>
                    )
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                    {editingRule ? "Ngày chạy kế tiếp" : "Ngày bắt đầu chạy"}
                  </label>
                  <input
                    type="date"
                    required
                    value={scheduleDate}
                    onChange={(e) => setScheduleDate(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                    Ngày kết thúc (tùy chọn)
                  </label>
                  <input
                    type="date"
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Tên gợi nhớ / Mô tả
                </label>
                <input
                  type="text"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Ví dụ: Tiền thuê nhà hàng tháng, Gói Internet FPT..."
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
                  {saving
                    ? "Đang lưu..."
                    : editingRule
                    ? "Lưu thay đổi"
                    : "Tạo lịch định kỳ"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
