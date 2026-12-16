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
import { api } from "../lib/api";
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

const CHART_COLORS = [
  "#4f46e5",
  "#10b981",
  "#f59e0b",
  "#ef4444",
  "#06b6d4",
  "#8b5cf6",
  "#ec4899",
  "#64748b",
];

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
  const categoryNameMap = new Map(categories.map((c) => [c.id, c.name]));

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
          <h1 className="text-2xl font-bold text-slate-900">Tổng quan tài chính</h1>
          <p className="text-sm text-slate-500 mt-1">
            Theo dõi tổng thu, tổng chi, số dư và phân bổ theo danh mục
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl bg-white border border-slate-200 p-1">
            <button
              onClick={() => setMode("monthly")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                mode === "monthly"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Theo tháng
            </button>
            <button
              onClick={() => setMode("all")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                mode === "all"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 hover:text-slate-900"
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
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700"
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
                className="w-24 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700"
              />
            </div>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* 3 thẻ KPI (UC-17, UC-18, UC-19, UC-20) */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <span className="text-sm font-medium text-slate-500">Tổng thu nhập</span>
            <div className="h-9 w-9 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <TrendingUp className="h-5 w-5" />
            </div>
          </div>
          <p className="text-2xl font-bold text-emerald-600">
            {loading ? "..." : formatCurrency(summary.total_income)}
          </p>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <span className="text-sm font-medium text-slate-500">Tổng chi tiêu</span>
            <div className="h-9 w-9 rounded-xl bg-rose-50 text-rose-600 flex items-center justify-center">
              <TrendingDown className="h-5 w-5" />
            </div>
          </div>
          <p className="text-2xl font-bold text-rose-600">
            {loading ? "..." : formatCurrency(summary.total_expense)}
          </p>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <span className="text-sm font-medium text-slate-500">Số dư hiện tại</span>
            <div className="h-9 w-9 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
              <Scale className="h-5 w-5" />
            </div>
          </div>
          <p
            className={`text-2xl font-bold ${
              isNegativeBalance ? "text-rose-600" : "text-slate-900"
            }`}
          >
            {loading ? "..." : formatCurrency(summary.balance)}
          </p>
        </div>
      </div>

      {/* Phân tích danh mục (UC-21) & Giao dịch gần đây */}
      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        <div className="lg:col-span-3 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
          <div className="flex items-center justify-between gap-3 mb-5">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Cơ cấu theo danh mục
              </h2>
              <p className="text-xs text-slate-500">
                Tổng: {formatCurrency(catStats.total)}
              </p>
            </div>
            <div className="inline-flex rounded-xl bg-slate-100 p-1">
              <button
                onClick={() => setChartType("expense")}
                className={`px-3 py-1 rounded-lg text-xs font-semibold cursor-pointer ${
                  chartType === "expense"
                    ? "bg-white text-rose-600 shadow-2xs"
                    : "text-slate-600"
                }`}
              >
                Chi tiêu
              </button>
              <button
                onClick={() => setChartType("income")}
                className={`px-3 py-1 rounded-lg text-xs font-semibold cursor-pointer ${
                  chartType === "income"
                    ? "bg-white text-emerald-600 shadow-2xs"
                    : "text-slate-600"
                }`}
              >
                Thu nhập
              </button>
            </div>
          </div>

          {catStats.items.length === 0 ? (
            <div className="py-16 text-center text-sm text-slate-400 border border-dashed border-slate-200 rounded-xl">
              Chưa có dữ liệu giao dịch trong kỳ đã chọn
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={pieData}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={52}
                      outerRadius={82}
                      paddingAngle={2}
                    >
                      {pieData.map((_, idx) => (
                        <Cell
                          key={idx}
                          fill={CHART_COLORS[idx % CHART_COLORS.length]}
                        />
                      ))}
                    </Pie>
                    <Tooltip
                      formatter={(val: number) => formatCurrency(val)}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>

              <div className="space-y-3 max-h-60 overflow-y-auto pr-1">
                {catStats.items.map((item, idx) => (
                  <div key={item.category_id} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-slate-800 flex items-center gap-2 truncate">
                        <span
                          className="h-2.5 w-2.5 rounded-full shrink-0"
                          style={{
                            backgroundColor:
                              CHART_COLORS[idx % CHART_COLORS.length],
                          }}
                        />
                        {item.category_name}
                      </span>
                      <span className="text-slate-500 font-semibold shrink-0">
                        {item.percentage}%
                      </span>
                    </div>
                    <div className="h-1.5 w-full bg-slate-100 rounded-full overflow-hidden">
                      <div
                        className="h-full rounded-full"
                        style={{
                          width: `${Math.min(100, Number(item.percentage))}%`,
                          backgroundColor:
                            CHART_COLORS[idx % CHART_COLORS.length],
                        }}
                      />
                    </div>
                    <p className="text-xs text-slate-400 text-right">
                      {formatCurrency(item.total_amount)}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* 5 giao dịch gần nhất */}
        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-6 shadow-xs flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-slate-900">
              Giao dịch gần đây
            </h2>
            <Link
              to="/transactions"
              className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
            >
              Xem tất cả
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {recentTx.length === 0 ? (
            <div className="flex-1 py-12 flex items-center justify-center text-sm text-slate-400 border border-dashed border-slate-200 rounded-xl">
              Chưa có giao dịch nào
            </div>
          ) : (
            <ul className="divide-y divide-slate-100">
              {recentTx.map((tx) => {
                const isIncome = tx.type === "income";
                return (
                  <li
                    key={tx.id}
                    className="py-3 flex items-center justify-between gap-3"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-slate-900 truncate">
                        {categoryNameMap.get(tx.category_id) ||
                          `Danh mục #${tx.category_id}`}
                      </p>
                      <p className="text-xs text-slate-400 truncate">
                        {formatDate(tx.transaction_date)}
                        {tx.description ? ` · ${tx.description}` : ""}
                      </p>
                    </div>
                    <span
                      className={`text-sm font-semibold whitespace-nowrap ${
                        isIncome ? "text-emerald-600" : "text-rose-600"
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
