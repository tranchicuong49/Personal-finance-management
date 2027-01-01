import { useCallback, useEffect, useState } from "react";
import {
  ArrowRight,
  Scale,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import { CategoryIcon } from "../components/CategoryIcon";
import { useTheme } from "../contexts/ThemeContext";
import { api } from "../lib/api";
import { getChartPalette, getChartUiTokens } from "../lib/chartTheme";
import {
  extractErrorMessage,
  formatCurrency,
  formatDate,
} from "../lib/format";
import type {
  BalanceResponse,
  Category,
  CategoryStatisticsResponse,
  MonthlyStatisticsResponse,
  Transaction,
  TransactionListResponse,
  TransactionType,
} from "../types/api";

function getMonthRange(year: number, month: number): { from: string; to: string } {
  const lastDay = new Date(year, month, 0).getDate();
  const mm = String(month).padStart(2, "0");
  const dd = String(lastDay).padStart(2, "0");
  return {
    from: `${year}-${mm}-01`,
    to: `${year}-${mm}-${dd}`,
  };
}

export function DashboardPage() {
  const { isDark } = useTheme();
  const chartPalette = getChartPalette(isDark);
  const chartTokens = getChartUiTokens(isDark);

  const now = new Date();
  const [mode, setMode] = useState<"monthly" | "all">("monthly");
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth() + 1);
  const [chartType, setChartType] = useState<TransactionType>("expense");

  const [summary, setSummary] = useState<BalanceResponse>({
    total_income: "0.00",
    total_expense: "0.00",
    balance: "0.00",
  });
  const [catStats, setCatStats] = useState<CategoryStatisticsResponse>({
    type: "expense",
    total: "0.00",
    items: [],
  });
  const [recentTx, setRecentTx] = useState<Transaction[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const catParams: Record<string, string> = { type: chartType };
      let summaryPromise: Promise<{ data: BalanceResponse | MonthlyStatisticsResponse }>;

      if (mode === "monthly") {
        summaryPromise = api.get<MonthlyStatisticsResponse>(
          "/statistics/monthly",
          { params: { year, month } }
        );
        const range = getMonthRange(year, month);
        catParams.date_from = range.from;
        catParams.date_to = range.to;
      } else {
        summaryPromise = api.get<BalanceResponse>("/statistics/balance");
      }

      const [sumRes, catStatRes, txRes, catListRes] = await Promise.all([
        summaryPromise,
        api.get<CategoryStatisticsResponse>("/statistics/by-category", {
          params: catParams,
        }),
        api.get<TransactionListResponse>("/transactions", {
          params: { page: 1, page_size: 5, order: "desc" },
        }),
        api.get<Category[]>("/categories"),
      ]);

      setSummary({
        total_income: sumRes.data.total_income,
        total_expense: sumRes.data.total_expense,
        balance: sumRes.data.balance,
      });
      setCatStats(catStatRes.data);
      setRecentTx(txRes.data.items);
      setCategories(catListRes.data);
    } catch (err) {
      setError(extractErrorMessage(err, "Không thể tải dữ liệu thống kê."));
    } finally {
      setLoading(false);
    }
  }, [mode, year, month, chartType]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const isNegativeBalance = Number(summary.balance) < 0;
  const categoryMap = new Map(categories.map((c) => [c.id, c]));

  const pieData = catStats.items.map((item) => ({
    name: item.category_name,
    value: Number(item.total_amount),
    percentage: item.percentage,
  }));

  return (
    <div className="space-y-6">
      {/* Header + Bộ lọc thời gian */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-100">
            Tổng quan tài chính
          </h1>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-1">
            Theo dõi tổng thu, tổng chi, số dư và phân bổ theo danh mục
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl bg-white dark:bg-[#181B22] border border-zinc-200 dark:border-[#262A34] p-1">
            <button
              onClick={() => setMode("monthly")}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                mode === "monthly"
                  ? "bg-[#F5B800] text-[#111318] shadow-2xs"
                  : "text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100"
              }`}
            >
              Theo tháng
            </button>
            <button
              onClick={() => setMode("all")}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                mode === "all"
                  ? "bg-[#F5B800] text-[#111318] shadow-2xs"
                  : "text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100"
              }`}
            >
              Toàn thời gian
            </button>
          </div>

          {mode === "monthly" && (
            <div className="flex items-center gap-2">
              <select
                value={month}
                onChange={(e) => setMonth(Number(e.target.value))}
                className="rounded-xl border border-zinc-200 dark:border-[#262A34] bg-white dark:bg-[#181B22] px-3 py-2 text-xs font-medium text-zinc-700 dark:text-zinc-200 focus:border-amber-500 focus:outline-none"
              >
                {Array.from({ length: 12 }, (_, idx) => idx + 1).map((m) => (
                  <option key={m} value={m}>
                    Tháng {m}
                  </option>
                ))}
              </select>
              <input
                type="number"
                min={1900}
                max={2100}
                value={year}
                onChange={(e) => setYear(Number(e.target.value) || now.getFullYear())}
                className="w-24 rounded-xl border border-zinc-200 dark:border-[#262A34] bg-white dark:bg-[#181B22] px-3 py-2 text-xs font-medium text-zinc-700 dark:text-zinc-200 focus:border-amber-500 focus:outline-none"
              />
            </div>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-200 dark:border-rose-500/30 px-4 py-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* 3 thẻ KPI (UC-17, UC-18, UC-19, UC-20) */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-5 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <span className="text-sm font-medium text-zinc-500 dark:text-zinc-400">
              Tổng thu nhập
            </span>
            <div className="h-9 w-9 rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center">
              <TrendingUp className="h-5 w-5" />
            </div>
          </div>
          <p className="text-2xl font-bold text-emerald-600 dark:text-emerald-400">
            {loading ? "..." : formatCurrency(summary.total_income)}
          </p>
        </div>

        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-5 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <span className="text-sm font-medium text-zinc-500 dark:text-zinc-400">
              Tổng chi tiêu
            </span>
            <div className="h-9 w-9 rounded-xl bg-rose-500/10 text-rose-600 dark:text-rose-400 flex items-center justify-center">
              <TrendingDown className="h-5 w-5" />
            </div>
          </div>
          <p className="text-2xl font-bold text-rose-600 dark:text-rose-400">
            {loading ? "..." : formatCurrency(summary.total_expense)}
          </p>
        </div>

        {/* Thẻ Số dư ròng nổi bật với điểm nhấn Vàng Gold thương hiệu */}
        <div className="bg-white dark:bg-[#181B22] rounded-2xl border border-amber-400/50 dark:border-amber-400/30 ring-1 ring-amber-400/15 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <span className="text-sm font-medium text-zinc-600 dark:text-zinc-300">
              Số dư hiện tại
            </span>
            <div className="h-9 w-9 rounded-xl bg-[#F5B800]/20 text-amber-700 dark:text-amber-300 flex items-center justify-center">
              <Scale className="h-5 w-5" />
            </div>
          </div>
          <p
            className={`text-2xl font-extrabold ${
              isNegativeBalance
                ? "text-rose-600 dark:text-rose-400"
                : "text-zinc-900 dark:text-amber-300"
            }`}
          >
            {loading ? "..." : formatCurrency(summary.balance)}
          </p>
        </div>
      </div>

      {/* Phân tích danh mục (UC-21) & Giao dịch gần đây */}
      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        <div className="lg:col-span-3 bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-6 shadow-xs">
          <div className="flex items-center justify-between gap-3 mb-5">
            <div>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">
                Cơ cấu theo danh mục
              </h2>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                Tổng:{" "}
                <span className="font-semibold text-zinc-700 dark:text-amber-300">
                  {formatCurrency(catStats.total)}
                </span>
              </p>
            </div>
            <div className="inline-flex rounded-xl bg-zinc-100 dark:bg-[#12141A] border border-zinc-200/70 dark:border-zinc-800 p-1">
              <button
                onClick={() => setChartType("expense")}
                className={`px-3 py-1 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                  chartType === "expense"
                    ? "bg-[#121418] text-amber-400 dark:bg-[#F5B800] dark:text-[#111318] shadow-2xs"
                    : "text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100"
                }`}
              >
                Chi tiêu
              </button>
              <button
                onClick={() => setChartType("income")}
                className={`px-3 py-1 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                  chartType === "income"
                    ? "bg-[#121418] text-amber-400 dark:bg-[#F5B800] dark:text-[#111318] shadow-2xs"
                    : "text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100"
                }`}
              >
                Thu nhập
              </button>
            </div>
          </div>

          {catStats.items.length === 0 ? (
            <div className="py-16 text-center text-sm text-zinc-400 dark:text-zinc-500 border border-dashed border-zinc-200 dark:border-zinc-800 rounded-xl">
              Chưa có dữ liệu giao dịch trong kỳ đã chọn
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
              <div className="h-56 relative">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={pieData}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={54}
                      outerRadius={84}
                      paddingAngle={2}
                      stroke={chartTokens.pieStroke}
                      strokeWidth={2.5}
                    >
                      {pieData.map((_, idx) => (
                        <Cell
                          key={idx}
                          fill={chartPalette[idx % chartPalette.length]}
                        />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={chartTokens.tooltipContentStyle}
                      labelStyle={chartTokens.tooltipLabelStyle}
                      itemStyle={chartTokens.tooltipItemStyle}
                      formatter={(val: number, name: string) => [
                        formatCurrency(val),
                        name,
                      ]}
                    />
                  </PieChart>
                </ResponsiveContainer>
                <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center px-6">
                  <span className="text-[11px] uppercase tracking-wider text-zinc-400 dark:text-zinc-500 font-medium">
                    {chartType === "expense" ? "Tổng chi" : "Tổng thu"}
                  </span>
                  <span className="text-xs font-bold text-zinc-800 dark:text-zinc-100 truncate max-w-[96px]">
                    {formatCurrency(catStats.total)}
                  </span>
                </div>
              </div>

              <div className="space-y-3 max-h-60 overflow-y-auto pr-1">
                {catStats.items.map((item, idx) => {
                  const sliceColor = chartPalette[idx % chartPalette.length];
                  return (
                    <div key={item.category_id} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-zinc-800 dark:text-zinc-200 flex items-center gap-2 truncate">
                          <span
                            className="h-2.5 w-2.5 rounded-full shrink-0"
                            style={{ backgroundColor: sliceColor }}
                          />
                          <CategoryIcon
                            icon={categoryMap.get(item.category_id)?.icon}
                            className="h-3.5 w-3.5 shrink-0 text-zinc-500 dark:text-zinc-400"
                          />
                          {item.category_name}
                        </span>
                        <span className="text-zinc-600 dark:text-amber-300 font-semibold shrink-0">
                          {item.percentage}%
                        </span>
                      </div>
                      <div className="h-1.5 w-full bg-zinc-100 dark:bg-zinc-800 rounded-full overflow-hidden">
                        <div
                          className="h-full rounded-full transition-all"
                          style={{
                            width: `${Math.min(100, Number(item.percentage))}%`,
                            backgroundColor: sliceColor,
                          }}
                        />
                      </div>
                      <p className="text-xs text-zinc-400 dark:text-zinc-500 text-right">
                        {formatCurrency(item.total_amount)}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* 5 giao dịch gần nhất */}
        <div className="lg:col-span-2 bg-white dark:bg-[#181B22] rounded-2xl border border-zinc-200 dark:border-[#262A34] p-6 shadow-xs flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-100">
              Giao dịch gần đây
            </h2>
            <Link
              to="/transactions"
              className="inline-flex items-center gap-1 text-xs font-bold text-amber-600 hover:text-amber-700 dark:text-amber-400 dark:hover:text-amber-300"
            >
              Xem tất cả
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {recentTx.length === 0 ? (
            <div className="flex-1 py-12 flex items-center justify-center text-sm text-zinc-400 dark:text-zinc-500 border border-dashed border-zinc-200 dark:border-zinc-800 rounded-xl">
              Chưa có giao dịch nào
            </div>
          ) : (
            <ul className="divide-y divide-zinc-100 dark:divide-zinc-800/80">
              {recentTx.map((tx) => {
                const isIncome = tx.type === "income";
                const cat = categoryMap.get(tx.category_id);
                return (
                  <li
                    key={tx.id}
                    className="py-3 flex items-center justify-between gap-3"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <div
                        className={`h-8 w-8 rounded-xl flex items-center justify-center shrink-0 ${
                          isIncome
                            ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                            : "bg-rose-500/10 text-rose-600 dark:text-rose-400"
                        }`}
                      >
                        <CategoryIcon icon={cat?.icon} className="h-4 w-4" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-sm font-medium text-zinc-900 dark:text-zinc-100 truncate">
                          {cat?.name || `Danh mục #${tx.category_id}`}
                        </p>
                        <p className="text-xs text-zinc-400 dark:text-zinc-500 truncate">
                          {formatDate(tx.transaction_date)}
                          {tx.description ? ` · ${tx.description}` : ""}
                        </p>
                      </div>
                    </div>
                    <span
                      className={`text-sm font-semibold whitespace-nowrap ${
                        isIncome
                          ? "text-emerald-600 dark:text-emerald-400"
                          : "text-rose-600 dark:text-rose-400"
                      }`}
                    >
                      {isIncome ? "+" : "-"}
                      {formatCurrency(tx.amount)}
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
