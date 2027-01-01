import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Archive,
  ArchiveRestore,
  ArrowLeftRight,
  ArrowRight,
  ArrowUpDown,
  Banknote,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CreditCard,
  Eye,
  EyeOff,
  Landmark,
  Pencil,
  Plus,
  Smartphone,
  Trash2,
  Wallet,
  X,
} from "lucide-react";
import { DatePicker } from "../components/DatePicker";
import { MoneyInput } from "../components/MoneyInput";
import { api } from "../lib/api";
import {
  extractErrorMessage,
  formatCurrency,
  formatDate,
  todayIsoDate,
} from "../lib/format";
import type {
  WalletItem,
  WalletListResponse,
  WalletTransfer,
  WalletTransferListResponse,
  WalletType,
} from "../types/api";

const TRANSFER_PAGE_SIZE = 8;

const WALLET_TYPE_META: Record<
  WalletType,
  { label: string; icon: typeof Wallet; defaultColor: string }
> = {
  cash: {
    label: "Tiền mặt",
    icon: Banknote,
    defaultColor: "#F5B800",
  },
  bank: {
    label: "Ngân hàng",
    icon: Landmark,
    defaultColor: "#0EA5E9",
  },
  ewallet: {
    label: "Ví điện tử",
    icon: Smartphone,
    defaultColor: "#EC4899",
  },
  credit: {
    label: "Thẻ tín dụng",
    icon: CreditCard,
    defaultColor: "#8B5CF6",
  },
  other: {
    label: "Nguồn khác",
    icon: Wallet,
    defaultColor: "#10B981",
  },
};

const WALLET_COLOR_PRESETS = [
  "#F5B800", // LYM Gold
  "#10B981", // Emerald
  "#0EA5E9", // Sky Blue
  "#8B5CF6", // Violet
  "#F97316", // Amber Orange
  "#EC4899", // Pink
  "#64748B", // Slate
];

export function WalletsPage() {
  const [wallets, setWallets] = useState<WalletItem[]>([]);
  const [totalBalance, setTotalBalance] = useState("0.00");
  const [showArchived, setShowArchived] = useState(false);
  const [loadingWallets, setLoadingWallets] = useState(true);

  // Toggle List thu gọn 1 dòng cho Danh sách ví
  const [walletsExpanded, setWalletsExpanded] = useState(false);

  const [transfers, setTransfers] = useState<WalletTransfer[]>([]);
  const [transferTotal, setTransferTotal] = useState(0);
  const [transferPage, setTransferPage] = useState(1);
  const [filterTransferWalletId, setFilterTransferWalletId] = useState("");
  const [loadingTransfers, setLoadingTransfers] = useState(true);

  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Modal Tạo / Cập nhật Ví (UC-24, UC-26)
  const [walletModalOpen, setWalletModalOpen] = useState(false);
  const [editingWallet, setEditingWallet] = useState<WalletItem | null>(null);
  const [wName, setWName] = useState("");
  const [wType, setWType] = useState<WalletType>("cash");
  const [wInitialBalance, setWInitialBalance] = useState("0");
  const [wColor, setWColor] = useState("#F5B800");
  const [walletFormError, setWalletFormError] = useState<string | null>(null);
  const [savingWallet, setSavingWallet] = useState(false);

  // Modal Chuyển tiền nội bộ giữa 2 ví (UC-28)
  const [transferModalOpen, setTransferModalOpen] = useState(false);
  const [fromWalletId, setFromWalletId] = useState("");
  const [toWalletId, setToWalletId] = useState("");
  const [transferAmount, setTransferAmount] = useState("");
  const [transferDate, setTransferDate] = useState(todayIsoDate());
  const [transferDesc, setTransferDesc] = useState("");
  const [transferFormError, setTransferFormError] = useState<string | null>(null);
  const [savingTransfer, setSavingTransfer] = useState(false);

  const fetchWallets = useCallback(async () => {
    setLoadingWallets(true);
    try {
      const res = await api.get<WalletListResponse>("/wallets", {
        params: { include_archived: true },
      });
      setWallets(res.data.items);
      setTotalBalance(res.data.total_balance);
    } catch (err) {
      setError(extractErrorMessage(err, "Không thể tải danh sách ví tiền."));
    } finally {
      setLoadingWallets(false);
    }
  }, []);

  const fetchTransfers = useCallback(async () => {
    setLoadingTransfers(true);
    try {
      const params: Record<string, string | number> = {
        page: transferPage,
        page_size: TRANSFER_PAGE_SIZE,
        order: "desc",
      };
      if (filterTransferWalletId) {
        params.wallet_id = Number(filterTransferWalletId);
      }
      const res = await api.get<WalletTransferListResponse>("/wallets/transfers", {
        params,
      });
      setTransfers(res.data.items);
      setTransferTotal(res.data.total);
    } catch (err) {
      setError(extractErrorMessage(err, "Không thể tải lịch sử chuyển tiền."));
    } finally {
      setLoadingTransfers(false);
    }
  }, [transferPage, filterTransferWalletId]);

  useEffect(() => {
    void fetchWallets();
  }, [fetchWallets]);

  useEffect(() => {
    void fetchTransfers();
  }, [fetchTransfers]);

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
  const archivedWallets = useMemo(
    () => wallets.filter((w) => w.is_archived),
    [wallets]
  );
  const displayedWallets = showArchived ? wallets : activeWallets;

  const openCreateWalletModal = () => {
    setEditingWallet(null);
    setWName("");
    setWType("cash");
    setWInitialBalance("0");
    setWColor(WALLET_TYPE_META.cash.defaultColor);
    setWalletFormError(null);
    setWalletModalOpen(true);
  };

  const openEditWalletModal = (wallet: WalletItem) => {
    setEditingWallet(wallet);
    setWName(wallet.name);
    setWType(wallet.type);
    // Loại bỏ phần ".00" thừa khi nạp lên ô nhập tiền
    const initNum = Number(wallet.initial_balance);
    const cleanInit =
      !Number.isNaN(initNum) && Number.isInteger(initNum)
        ? String(initNum)
        : wallet.initial_balance;
    setWInitialBalance(cleanInit);
    setWColor(wallet.color || WALLET_TYPE_META[wallet.type].defaultColor);
    setWalletFormError(null);
    setWalletModalOpen(true);
  };

  const handleWalletTypeSelect = (nextType: WalletType) => {
    setWType(nextType);
    if (!editingWallet) {
      setWColor(WALLET_TYPE_META[nextType].defaultColor);
    }
  };

  const handleSaveWallet = async (e: FormEvent) => {
    e.preventDefault();
    setWalletFormError(null);
    setSuccessMsg(null);

    const nextInitialNum = Number(wInitialBalance || "0");
    if (editingWallet) {
      const netDelta =
        Number(editingWallet.current_balance) -
        Number(editingWallet.initial_balance);
      const projectedBalance = nextInitialNum + netDelta;
      if (
        projectedBalance < 0 &&
        projectedBalance <= Number(editingWallet.current_balance)
      ) {
        const minRequired = Math.max(0, -netDelta);
        setWalletFormError(
          `Số dư đầu kỳ tối thiểu phải từ ${formatCurrency(
            minRequired
          )} trở lên để số dư hiện tại của ví không bị âm.`
        );
        return;
      }
    }

    setSavingWallet(true);
    try {
      const payload = {
        name: wName.trim(),
        type: wType,
        initial_balance: wInitialBalance.trim() || "0",
        icon: wType,
        color: wColor,
      };
      if (editingWallet) {
        await api.patch(`/wallets/${editingWallet.id}`, payload);
        setSuccessMsg(`Đã cập nhật ví "${payload.name}".`);
      } else {
        await api.post("/wallets", payload);
        setSuccessMsg(`Đã tạo ví mới "${payload.name}".`);
      }
      setWalletModalOpen(false);
      await fetchWallets();
    } catch (err) {
      setWalletFormError(extractErrorMessage(err, "Lưu thông tin ví thất bại."));
    } finally {
      setSavingWallet(false);
    }
  };

  const handleToggleArchive = async (wallet: WalletItem) => {
    setError(null);
    setSuccessMsg(null);
    try {
      const nextArchived = !wallet.is_archived;
      await api.patch(`/wallets/${wallet.id}`, { is_archived: nextArchived });
      setSuccessMsg(
        nextArchived
          ? `Đã chuyển ví "${wallet.name}" vào lưu trữ.`
          : `Đã khôi phục ví "${wallet.name}" hoạt động trở lại.`
      );
      await fetchWallets();
    } catch (err) {
      setError(
        extractErrorMessage(err, "Không thể thay đổi trạng thái lưu trữ ví.")
      );
    }
  };

  const handleDeleteWallet = async (wallet: WalletItem) => {
    if (
      !window.confirm(
        `Bạn có chắc muốn xóa vĩnh viễn ví "${wallet.name}"? (Nếu ví đã có giao dịch, hãy dùng tính năng Lưu trữ để giữ lịch sử)`
      )
    ) {
      return;
    }
    setError(null);
    setSuccessMsg(null);
    try {
      await api.delete(`/wallets/${wallet.id}`);
      setSuccessMsg(`Đã xóa ví "${wallet.name}".`);
      await fetchWallets();
    } catch (err) {
      setError(
        extractErrorMessage(
          err,
          "Không thể xóa ví đang được sử dụng. Bạn có thể bấm Lưu trữ để ẩn ví này."
        )
      );
    }
  };

  const openTransferModal = (preselectedFromId?: number) => {
    if (activeWallets.length < 2) {
      setError("Cần ít nhất 2 ví đang hoạt động để thực hiện chuyển tiền nội bộ.");
      return;
    }
    const defaultFrom =
      preselectedFromId && activeWallets.some((w) => w.id === preselectedFromId)
        ? preselectedFromId
        : activeWallets[0].id;
    const defaultTo =
      activeWallets.find((w) => w.id !== defaultFrom)?.id ?? activeWallets[1].id;

    setFromWalletId(String(defaultFrom));
    setToWalletId(String(defaultTo));
    setTransferAmount("");
    setTransferDate(todayIsoDate());
    setTransferDesc("");
    setTransferFormError(null);
    setTransferModalOpen(true);
  };

  const handleSwapTransferWallets = () => {
    setFromWalletId(toWalletId);
    setToWalletId(fromWalletId);
  };

  const selectedSourceWallet = fromWalletId
    ? walletMap.get(Number(fromWalletId))
    : undefined;

  const handleCreateTransfer = async (e: FormEvent) => {
    e.preventDefault();
    if (!fromWalletId || !toWalletId) {
      setTransferFormError("Vui lòng chọn đầy đủ ví nguồn và ví đích.");
      return;
    }
    if (fromWalletId === toWalletId) {
      setTransferFormError("Ví nguồn và ví đích phải khác nhau.");
      return;
    }
    if (selectedSourceWallet) {
      const avail = Math.max(0, Number(selectedSourceWallet.current_balance));
      if (Number(transferAmount) > avail) {
        setTransferFormError(
          `Số dư ví "${selectedSourceWallet.name}" không đủ (hiện có ${formatCurrency(
            avail
          )}).`
        );
        return;
      }
    }

    setTransferFormError(null);
    setSuccessMsg(null);
    setSavingTransfer(true);
    try {
      await api.post("/wallets/transfers", {
        from_wallet_id: Number(fromWalletId),
        to_wallet_id: Number(toWalletId),
        amount: transferAmount.trim(),
        transfer_date: transferDate,
        description: transferDesc.trim() ? transferDesc.trim() : null,
      });
      setTransferModalOpen(false);
      setSuccessMsg("Đã ghi nhận chuyển tiền nội bộ và đồng bộ số dư hai ví.");
      setTransferPage(1);
      await Promise.all([fetchWallets(), fetchTransfers()]);
    } catch (err) {
      setTransferFormError(
        extractErrorMessage(err, "Chuyển tiền giữa các ví thất bại.")
      );
    } finally {
      setSavingTransfer(false);
    }
  };

  const handleDeleteTransfer = async (tr: WalletTransfer) => {
    if (
      !window.confirm(
        "Xóa bản ghi chuyển tiền nội bộ này? Số dư của 2 ví liên quan sẽ tự động được hoàn lại."
      )
    ) {
      return;
    }
    setError(null);
    setSuccessMsg(null);
    try {
      await api.delete(`/wallets/transfers/${tr.id}`);
      setSuccessMsg("Đã hoàn tác giao dịch chuyển tiền nội bộ.");
      if (transfers.length === 1 && transferPage > 1) {
        setTransferPage((p) => p - 1);
      } else {
        await fetchTransfers();
      }
      await fetchWallets();
    } catch (err) {
      setError(extractErrorMessage(err, "Không thể xóa giao dịch chuyển tiền."));
    }
  };

  const totalTransferPages = Math.max(
    1,
    Math.ceil(transferTotal / TRANSFER_PAGE_SIZE)
  );
  const isNegativeTotal = Number(totalBalance) < 0;

  return (
    <div className="space-y-6">
      {/* Tiêu đề & Cụm nút thao tác chính */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-100">
            Ví tiền & Nguồn vốn
          </h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Quản lý số dư thực tế trên từng nguồn tiền và điều chuyển vốn nội bộ
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => openTransferModal()}
            disabled={activeWallets.length < 2}
            title={
              activeWallets.length < 2
                ? "Tạo ít nhất 2 ví đang hoạt động để chuyển tiền nội bộ"
                : "Chuyển tiền giữa hai ví"
            }
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#121418] hover:bg-zinc-800 dark:bg-[#181B22] dark:hover:bg-zinc-800 disabled:opacity-45 disabled:cursor-not-allowed text-amber-400 border border-zinc-800 dark:border-[#262A34] font-semibold px-4 py-2.5 text-sm shadow-xs transition-colors cursor-pointer"
          >
            <ArrowLeftRight className="h-4 w-4" />
            Chuyển tiền nội bộ
          </button>

          <button
            type="button"
            onClick={openCreateWalletModal}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#F5B800] hover:bg-[#EAB308] text-[#111318] font-bold px-4 py-2.5 text-sm shadow-xs transition-colors cursor-pointer"
          >
            <Plus className="h-4 w-4" strokeWidth={2.5} />
            Tạo ví mới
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

      {/* 2 Thẻ chỉ số tổng quan gọn gàng (đã bỏ thẻ Lượt chuyển tiền nội bộ) */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-amber-400/50 dark:border-amber-400/30 ring-1 ring-amber-400/15 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-zinc-600 dark:text-zinc-300">
              Tổng tài sản ví hoạt động
            </span>
            <div className="h-9 w-9 rounded-xl bg-[#F5B800]/20 text-amber-700 dark:text-amber-300 flex items-center justify-center">
              <Wallet className="h-5 w-5" />
            </div>
          </div>
          <p
            className={`text-2xl font-extrabold ${
              isNegativeTotal
                ? "text-rose-600 dark:text-rose-400"
                : "text-zinc-900 dark:text-amber-300"
            }`}
          >
            {loadingWallets ? "..." : formatCurrency(totalBalance)}
          </p>
          <p className="text-xs text-zinc-400 dark:text-zinc-500 mt-1">
            Tự động đồng bộ từ thu/chi, chuyển ví & sổ nợ (không cho phép âm ví)
          </p>
        </div>

        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-5 shadow-xs">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-zinc-500 dark:text-zinc-400">
              Nguồn tiền đang quản lý
            </span>
            <div className="h-9 w-9 rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center">
              <Landmark className="h-5 w-5" />
            </div>
          </div>
          <p className="text-2xl font-bold text-zinc-900 dark:text-zinc-100">
            {loadingWallets ? "..." : `${activeWallets.length} ví hoạt động`}
          </p>
          <p className="text-xs text-zinc-400 dark:text-zinc-500 mt-1">
            {archivedWallets.length > 0
              ? `Đang ẩn/lưu trữ ${archivedWallets.length} ví cũ`
              : "Chưa có ví nào trong mục lưu trữ"}
          </p>
        </div>
      </div>

      {/* Khu vực Danh sách các ví dạng Toggle List (1 dòng gọn — bấm mới xổ ra) */}
      <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] shadow-xs overflow-hidden">
        <div
          role="button"
          tabIndex={0}
          onClick={() => setWalletsExpanded((prev) => !prev)}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              setWalletsExpanded((prev) => !prev);
            }
          }}
          className="px-5 py-4 flex items-center justify-between gap-3 hover:bg-zinc-50/80 dark:hover:bg-zinc-800/40 transition-colors cursor-pointer select-none"
        >
          <div className="flex items-center gap-3 min-w-0">
            <div className="h-7 w-7 rounded-lg bg-[#F5B800]/15 text-amber-600 dark:text-amber-300 flex items-center justify-center shrink-0">
              {walletsExpanded ? (
                <ChevronDown className="h-4 w-4" />
              ) : (
                <ChevronRight className="h-4 w-4" />
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2 min-w-0">
              <span className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                Danh sách các ví
              </span>
              <span className="px-2.5 py-0.5 rounded-full bg-zinc-100 dark:bg-zinc-800 text-xs font-semibold text-zinc-600 dark:text-zinc-300">
                {activeWallets.length} đang hoạt động
                {archivedWallets.length > 0
                  ? ` · ${archivedWallets.length} lưu trữ`
                  : ""}
              </span>
            </div>
          </div>

          <span className="text-xs font-medium text-amber-600 dark:text-amber-400 shrink-0">
            {walletsExpanded ? "Thu gọn" : "Bấm để xem chi tiết"}
          </span>
        </div>

        {walletsExpanded && (
          <div className="px-5 pb-5 pt-2 border-t border-zinc-100 dark:border-zinc-800/80 space-y-4">
            {archivedWallets.length > 0 && (
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => setShowArchived((v) => !v)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-zinc-50 dark:bg-[#12141A] border border-zinc-200 dark:border-zinc-700 text-xs font-semibold text-zinc-600 dark:text-zinc-300 hover:border-amber-400 transition-colors cursor-pointer"
                >
                  {showArchived ? (
                    <>
                      <EyeOff className="h-3.5 w-3.5 text-amber-500" />
                      Ẩn ví lưu trữ ({archivedWallets.length})
                    </>
                  ) : (
                    <>
                      <Eye className="h-3.5 w-3.5 text-amber-500" />
                      Hiện ví lưu trữ ({archivedWallets.length})
                    </>
                  )}
                </button>
              </div>
            )}

            {loadingWallets ? (
              <div className="py-10 text-center text-sm text-zinc-500 dark:text-zinc-400">
                Đang tải danh sách ví...
              </div>
            ) : displayedWallets.length === 0 ? (
              <div className="rounded-xl border border-dashed border-zinc-300 dark:border-zinc-700 py-10 px-4 text-center">
                <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-100">
                  Bạn chưa tạo ví tiền nào
                </p>
                <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
                  Hãy bấm &ldquo;Tạo ví mới&rdquo; ở góc trên để thêm Tiền mặt, Ngân
                  hàng hoặc Ví điện tử.
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {displayedWallets.map((wallet) => {
                  const meta =
                    WALLET_TYPE_META[wallet.type] || WALLET_TYPE_META.other;
                  const IconComp = meta.icon;
                  const accentColor = wallet.color || meta.defaultColor;
                  const netDelta =
                    Number(wallet.current_balance) -
                    Number(wallet.initial_balance);
                  const isNegative = Number(wallet.current_balance) < 0;

                  return (
                    <div
                      key={wallet.id}
                      className={`relative bg-zinc-50/70 dark:bg-[#12141A] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-4 flex flex-col justify-between overflow-hidden transition-opacity ${
                        wallet.is_archived ? "opacity-65" : ""
                      }`}
                    >
                      <div
                        className="absolute inset-x-0 top-0 h-1"
                        style={{ backgroundColor: accentColor }}
                      />

                      <div>
                        <div className="flex items-start justify-between gap-2 mb-3 pt-1">
                          <div className="flex items-center gap-3 min-w-0">
                            <div
                              className="h-9 w-9 rounded-xl flex items-center justify-center shrink-0"
                              style={{
                                backgroundColor: `${accentColor}20`,
                                color: accentColor,
                              }}
                            >
                              <IconComp className="h-4 w-4" />
                            </div>
                            <div className="min-w-0">
                              <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 truncate">
                                {wallet.name}
                              </h3>
                              <div className="flex items-center gap-1.5 mt-0.5">
                                <span className="text-xs text-zinc-500 dark:text-zinc-400">
                                  {meta.label}
                                </span>
                                {wallet.is_archived && (
                                  <span className="px-2 py-0.5 rounded-md bg-zinc-200 dark:bg-zinc-800 text-[10px] font-bold uppercase text-zinc-600 dark:text-zinc-400">
                                    Đã lưu trữ
                                  </span>
                                )}
                              </div>
                            </div>
                          </div>
                        </div>

                        <div className="mb-3">
                          <p className="text-xs text-zinc-400 dark:text-zinc-500 mb-0.5">
                            Số dư hiện tại
                          </p>
                          <p
                            className={`text-lg font-extrabold ${
                              isNegative
                                ? "text-rose-600 dark:text-rose-400"
                                : "text-zinc-900 dark:text-zinc-100"
                            }`}
                          >
                            {formatCurrency(wallet.current_balance)}
                          </p>
                        </div>

                        <div className="flex items-center justify-between text-xs text-zinc-500 dark:text-zinc-400 pt-2.5 border-t border-zinc-200/70 dark:border-zinc-800">
                          <span>
                            Đầu kỳ: {formatCurrency(wallet.initial_balance)}
                          </span>
                          <span
                            className={`font-semibold ${
                              netDelta > 0
                                ? "text-emerald-600 dark:text-emerald-400"
                                : netDelta < 0
                                ? "text-rose-600 dark:text-rose-400"
                                : "text-zinc-400"
                            }`}
                          >
                            {netDelta > 0 ? "+" : ""}
                            {formatCurrency(netDelta)}
                          </span>
                        </div>
                      </div>

                      <div className="flex items-center justify-between gap-2 mt-3 pt-2.5 border-t border-zinc-200/70 dark:border-zinc-800">
                        {!wallet.is_archived && activeWallets.length >= 2 ? (
                          <button
                            type="button"
                            onClick={() => openTransferModal(wallet.id)}
                            className="inline-flex items-center gap-1.5 text-xs font-bold text-amber-600 hover:text-amber-700 dark:text-amber-400 dark:hover:text-amber-300 cursor-pointer"
                          >
                            <ArrowLeftRight className="h-3.5 w-3.5" />
                            Chuyển tiền
                          </button>
                        ) : (
                          <span className="text-[11px] text-zinc-400 dark:text-zinc-500">
                            Tạo {formatDate(wallet.created_at)}
                          </span>
                        )}

                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => openEditWalletModal(wallet)}
                            title="Chỉnh sửa ví"
                            className="p-1.5 rounded-lg text-zinc-500 dark:text-zinc-400 hover:text-amber-600 dark:hover:text-amber-400 hover:bg-amber-500/10 cursor-pointer"
                          >
                            <Pencil className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleToggleArchive(wallet)}
                            title={
                              wallet.is_archived
                                ? "Khôi phục ví hoạt động"
                                : "Lưu trữ / Ẩn ví này"
                            }
                            className="p-1.5 rounded-lg text-zinc-500 dark:text-zinc-400 hover:text-sky-600 dark:hover:text-sky-400 hover:bg-sky-500/10 cursor-pointer"
                          >
                            {wallet.is_archived ? (
                              <ArchiveRestore className="h-4 w-4" />
                            ) : (
                              <Archive className="h-4 w-4" />
                            )}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteWallet(wallet)}
                            title="Xóa vĩnh viễn ví"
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
        )}
      </div>

      {/* Lịch sử chuyển tiền nội bộ hiển thị trực tiếp */}
      <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] shadow-xs overflow-hidden">
        <div className="px-5 py-4 border-b border-zinc-100 dark:border-zinc-800/80 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
              Lịch sử chuyển tiền nội bộ
            </h2>
            <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5">
              Theo dõi các khoản điều chuyển giữa các ví của bạn
            </p>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-xs text-zinc-500 dark:text-zinc-400 whitespace-nowrap">
              Lọc theo ví:
            </span>
            <select
              value={filterTransferWalletId}
              onChange={(e) => {
                setFilterTransferWalletId(e.target.value);
                setTransferPage(1);
              }}
              className="rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-800 dark:text-zinc-200 px-3 py-1.5 text-xs font-medium focus:border-amber-500 focus:outline-none"
            >
              <option value="">Tất cả các ví</option>
              {wallets.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </select>
          </div>
        </div>

        {loadingTransfers ? (
          <div className="py-10 text-center text-sm text-zinc-500 dark:text-zinc-400">
            Đang tải lịch sử chuyển tiền...
          </div>
        ) : transfers.length === 0 ? (
          <div className="py-10 text-center text-sm text-zinc-400 dark:text-zinc-500 px-4">
            Chưa có giao dịch chuyển tiền nội bộ nào.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-zinc-100 dark:border-zinc-800 bg-zinc-50/80 dark:bg-[#12141A] text-xs font-semibold text-zinc-500 dark:text-zinc-400 uppercase">
                  <th className="py-3 px-4">Ngày chuyển</th>
                  <th className="py-3 px-4">Luồng chuyển tiền</th>
                  <th className="py-3 px-4">Ghi chú</th>
                  <th className="py-3 px-4 text-right">Số tiền</th>
                  <th className="py-3 px-4 text-right">Hoàn tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/80 text-sm">
                {transfers.map((tr) => {
                  const fromW = walletMap.get(tr.from_wallet_id);
                  const toW = walletMap.get(tr.to_wallet_id);
                  return (
                    <tr
                      key={tr.id}
                      className="hover:bg-zinc-50/80 dark:hover:bg-zinc-800/40 transition-colors"
                    >
                      <td className="py-3.5 px-4 whitespace-nowrap text-zinc-600 dark:text-zinc-400">
                        {formatDate(tr.transfer_date)}
                      </td>
                      <td className="py-3.5 px-4 whitespace-nowrap">
                        <div className="inline-flex items-center gap-2 font-medium">
                          <span className="px-2.5 py-1 rounded-lg bg-zinc-100 dark:bg-zinc-800 text-zinc-800 dark:text-zinc-200 text-xs font-semibold">
                            {fromW ? fromW.name : `Ví #${tr.from_wallet_id}`}
                          </span>
                          <ArrowRight className="h-3.5 w-3.5 text-amber-500 shrink-0" />
                          <span className="px-2.5 py-1 rounded-lg bg-amber-500/15 text-amber-700 dark:text-amber-300 text-xs font-semibold">
                            {toW ? toW.name : `Ví #${tr.to_wallet_id}`}
                          </span>
                        </div>
                      </td>
                      <td className="py-3.5 px-4 text-zinc-700 dark:text-zinc-300 max-w-xs truncate">
                        {tr.description || (
                          <span className="text-zinc-400 dark:text-zinc-500 italic">
                            Chuyển tiền nội bộ
                          </span>
                        )}
                      </td>
                      <td className="py-3.5 px-4 whitespace-nowrap text-right font-bold text-zinc-900 dark:text-amber-300">
                        {formatCurrency(tr.amount)}
                      </td>
                      <td className="py-3.5 px-4 whitespace-nowrap text-right">
                        <button
                          type="button"
                          onClick={() => handleDeleteTransfer(tr)}
                          title="Xóa & hoàn lại số dư 2 ví"
                          className="p-1.5 rounded-lg text-zinc-500 dark:text-zinc-400 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-rose-500/10 cursor-pointer"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {transferTotal > 0 && (
          <div className="px-4 py-3 border-t border-zinc-100 dark:border-zinc-800 flex items-center justify-between text-xs text-zinc-500 dark:text-zinc-400">
            <span>
              Trang {transferPage}/{totalTransferPages}
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={transferPage <= 1}
                onClick={() => setTransferPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-zinc-200 dark:border-zinc-700 disabled:opacity-40 hover:bg-zinc-50 dark:hover:bg-zinc-800 cursor-pointer"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Trước
              </button>
              <button
                type="button"
                disabled={transferPage >= totalTransferPages}
                onClick={() =>
                  setTransferPage((p) => Math.min(totalTransferPages, p + 1))
                }
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-zinc-200 dark:border-zinc-700 disabled:opacity-40 hover:bg-zinc-50 dark:hover:bg-zinc-800 cursor-pointer"
              >
                Sau
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Modal Tạo / Chỉnh sửa Ví (UC-24, UC-26) */}
      {walletModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[1px] flex items-center justify-center p-4">
          <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] shadow-xl w-full max-w-md p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">
                {editingWallet ? "Cập nhật thông tin ví" : "Tạo ví / nguồn tiền mới"}
              </h3>
              <button
                type="button"
                onClick={() => setWalletModalOpen(false)}
                className="p-1.5 rounded-lg text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {walletFormError && (
              <div className="mb-4 rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 px-3.5 py-2.5 text-sm text-rose-700 dark:text-rose-300">
                {walletFormError}
              </div>
            )}

            <form onSubmit={handleSaveWallet} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Tên ví
                </label>
                <input
                  type="text"
                  required
                  maxLength={100}
                  value={wName}
                  onChange={(e) => setWName(e.target.value)}
                  placeholder="Ví dụ: Tiền mặt, Vietcombank, MoMo..."
                  className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none focus:ring-2 focus:ring-amber-500/20"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Loại nguồn tiền
                </label>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                  {(Object.keys(WALLET_TYPE_META) as WalletType[]).map((tKey) => {
                    const item = WALLET_TYPE_META[tKey];
                    const TypeIcon = item.icon;
                    const active = wType === tKey;
                    return (
                      <button
                        key={tKey}
                        type="button"
                        onClick={() => handleWalletTypeSelect(tKey)}
                        className={`flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-semibold border transition-colors cursor-pointer ${
                          active
                            ? "bg-[#F5B800]/15 border-[#F5B800] text-amber-800 dark:text-amber-300"
                            : "border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 hover:bg-zinc-50 dark:hover:bg-zinc-800"
                        }`}
                      >
                        <TypeIcon className="h-3.5 w-3.5 shrink-0" />
                        <span className="truncate">{item.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Số dư đầu kỳ (VNĐ)
                </label>
                <MoneyInput
                  required
                  allowZero
                  value={wInitialBalance}
                  onValueChange={setWInitialBalance}
                  placeholder="Ví dụ: 1 000 000"
                  className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none focus:ring-2 focus:ring-amber-500/20"
                />
                <p className="text-[11px] text-zinc-400 dark:text-zinc-500 mt-1">
                  Số tiền thực tế đang có sẵn trong ví lúc bắt đầu theo dõi (không âm).
                </p>
              </div>

              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Màu sắc nhận diện
                </label>
                <div className="flex flex-wrap items-center gap-2.5">
                  {WALLET_COLOR_PRESETS.map((hex) => {
                    const selected = wColor.toLowerCase() === hex.toLowerCase();
                    return (
                      <button
                        key={hex}
                        type="button"
                        onClick={() => setWColor(hex)}
                        className={`h-8 w-8 rounded-full flex items-center justify-center transition-transform cursor-pointer ${
                          selected
                            ? "ring-2 ring-offset-2 ring-zinc-900 dark:ring-amber-300 dark:ring-offset-[#181B22] scale-110"
                            : "opacity-80 hover:opacity-100"
                        }`}
                        style={{ backgroundColor: hex }}
                      >
                        {selected && (
                          <Check className="h-4 w-4 text-[#111318]" strokeWidth={3} />
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={() => setWalletModalOpen(false)}
                  className="rounded-xl border border-zinc-200 dark:border-zinc-700 px-4 py-2 text-sm font-medium text-zinc-700 dark:text-zinc-300 hover:bg-zinc-50 dark:hover:bg-zinc-800 cursor-pointer"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={savingWallet}
                  className="rounded-xl bg-[#F5B800] hover:bg-[#EAB308] disabled:opacity-60 text-[#111318] font-bold px-4 py-2 text-sm cursor-pointer"
                >
                  {savingWallet
                    ? "Đang lưu..."
                    : editingWallet
                    ? "Lưu thay đổi"
                    : "Tạo ví"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal Chuyển tiền nội bộ giữa 2 ví (UC-28) */}
      {transferModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[1px] flex items-center justify-center p-4">
          <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] shadow-xl w-full max-w-md p-6">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">
                  Chuyển tiền nội bộ
                </h3>
                <p className="text-xs text-zinc-500 dark:text-zinc-400">
                  Điều chuyển vốn giữa 2 ví, không tính vào thu nhập hay chi tiêu
                </p>
              </div>
              <button
                type="button"
                onClick={() => setTransferModalOpen(false)}
                className="p-1.5 rounded-lg text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {transferFormError && (
              <div className="mb-4 rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 px-3.5 py-2.5 text-sm text-rose-700 dark:text-rose-300">
                {transferFormError}
              </div>
            )}

            <form onSubmit={handleCreateTransfer} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Từ ví nguồn
                </label>
                <select
                  required
                  value={fromWalletId}
                  onChange={(e) => setFromWalletId(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none"
                >
                  {activeWallets.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name} ({formatCurrency(w.current_balance)})
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex justify-center -my-1">
                <button
                  type="button"
                  onClick={handleSwapTransferWallets}
                  title="Đảo chiều ví nguồn và ví đích"
                  className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-zinc-100 dark:bg-zinc-800 hover:bg-[#F5B800] hover:text-[#111318] text-xs font-semibold text-zinc-600 dark:text-zinc-300 transition-colors cursor-pointer"
                >
                  <ArrowUpDown className="h-3.5 w-3.5" />
                  Đảo chiều
                </button>
              </div>

              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Sang ví đích
                </label>
                <select
                  required
                  value={toWalletId}
                  onChange={(e) => setToWalletId(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none"
                >
                  {activeWallets.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name} ({formatCurrency(w.current_balance)})
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                    Số tiền chuyển (VNĐ)
                  </label>
                  <MoneyInput
                    required
                    value={transferAmount}
                    onValueChange={setTransferAmount}
                    placeholder="500 000"
                    className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                    Ngày chuyển
                  </label>
                  <DatePicker
                    required
                    value={transferDate}
                    onChange={setTransferDate}
                    className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                  Ghi chú (tùy chọn)
                </label>
                <input
                  type="text"
                  value={transferDesc}
                  onChange={(e) => setTransferDesc(e.target.value)}
                  placeholder="Ví dụ: Rút tiền mặt ATM, nạp ví MoMo..."
                  className="w-full rounded-xl border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3.5 py-2.5 text-sm focus:border-amber-500 focus:outline-none"
                />
              </div>

              <div className="flex justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={() => setTransferModalOpen(false)}
                  className="rounded-xl border border-zinc-200 dark:border-zinc-700 px-4 py-2 text-sm font-medium text-zinc-700 dark:text-zinc-300 hover:bg-zinc-50 dark:hover:bg-zinc-800 cursor-pointer"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={savingTransfer || fromWalletId === toWalletId}
                  className="rounded-xl bg-[#F5B800] hover:bg-[#EAB308] disabled:opacity-60 text-[#111318] font-bold px-4 py-2 text-sm cursor-pointer"
                >
                  {savingTransfer ? "Đang chuyển..." : "Xác nhận chuyển"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
