import {
  ArrowLeftRight,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Moon,
  Repeat,
  Sun,
  Target,
  UserCircle2,
  Wallet,
  WalletCards,
} from "lucide-react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { useTheme } from "../contexts/ThemeContext";

const navItems = [
  { to: "/", label: "Tổng quan", icon: LayoutDashboard, end: true },
  { to: "/wallets", label: "Ví tiền", icon: WalletCards, end: false },
  { to: "/transactions", label: "Giao dịch", icon: ArrowLeftRight, end: false },
  { to: "/budgets", label: "Ngân sách", icon: Target, end: false },
  { to: "/recurring", label: "Định kỳ", icon: Repeat, end: false },
  { to: "/categories", label: "Danh mục", icon: FolderKanban, end: false },
  { to: "/profile", label: "Hồ sơ & Bảo mật", icon: UserCircle2, end: false },
];

export function AppLayout() {
  const { user, logout } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="min-h-screen bg-[#F7F8FA] dark:bg-[#0F1115] text-zinc-900 dark:text-zinc-100 flex flex-col md:flex-row transition-colors duration-200">
      {/* Sidebar thương hiệu Đen – Vàng cố định (Hybrid Signature) */}
      <aside className="w-full md:w-64 bg-[#121418] text-zinc-100 border-b md:border-b-0 md:border-r border-zinc-800/90 flex flex-col shrink-0">
        <div className="h-16 px-5 flex items-center justify-between border-b border-zinc-800/80">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-[#FACC15] to-[#EAB308] text-[#111318] flex items-center justify-center shadow-md shadow-amber-500/20">
              <Wallet className="h-5 w-5" strokeWidth={2.3} />
            </div>
            <div>
              <p className="font-extrabold text-white tracking-wide leading-tight">
                LYM
              </p>
              <p className="text-[11px] font-medium text-amber-400/90">
                Quản lý thu chi
              </p>
            </div>
          </div>

          <div className="flex md:hidden items-center gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              title={isDark ? "Chuyển sang chế độ Sáng" : "Chuyển sang chế độ Tối"}
              className="p-2 rounded-lg border border-zinc-700/80 bg-zinc-800/70 text-amber-400 hover:bg-zinc-800 cursor-pointer"
            >
              {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <button
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-zinc-300 hover:text-rose-400 px-2.5 py-1.5 rounded-lg border border-zinc-700/80 bg-zinc-800/50"
            >
              <LogOut className="h-3.5 w-3.5" />
              Đăng xuất
            </button>
          </div>
        </div>

        <nav className="p-3 flex md:flex-col gap-1.5 overflow-x-auto md:flex-1">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm transition-all whitespace-nowrap ${
                  isActive
                    ? "bg-[#F5B800] text-[#111318] font-bold shadow-sm shadow-amber-500/20"
                    : "font-medium text-zinc-400 hover:bg-zinc-800/80 hover:text-zinc-100"
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="hidden md:block p-4 border-t border-zinc-800/80 space-y-3">
          {/* Công tắc chuyển đổi giao diện Sáng (Hybrid) / Tối (Full Dark) */}
          <button
            type="button"
            onClick={toggleTheme}
            className="w-full flex items-center justify-between px-3 py-2 rounded-xl bg-zinc-900/90 hover:bg-zinc-800/90 border border-zinc-800 text-xs font-medium text-zinc-300 transition-colors cursor-pointer"
          >
            <span className="flex items-center gap-2">
              {isDark ? (
                <Moon className="h-3.5 w-3.5 text-amber-400" />
              ) : (
                <Sun className="h-3.5 w-3.5 text-amber-400" />
              )}
              <span>{isDark ? "Chế độ Tối" : "Chế độ Sáng"}</span>
            </span>
            <span className="px-2 py-0.5 rounded-md bg-amber-400/15 text-amber-300 text-[11px] font-semibold">
              {isDark ? "Dark" : "Light"}
            </span>
          </button>

          <div className="flex items-center gap-3 px-1">
            <div className="h-9 w-9 rounded-full bg-amber-400/15 border border-amber-400/30 text-amber-300 font-bold flex items-center justify-center text-sm uppercase shrink-0">
              {(user?.full_name || user?.username)?.slice(0, 2) || "U"}
            </div>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-zinc-100 truncate">
                {user?.full_name || user?.username}
              </p>
              <p className="text-xs text-zinc-400 truncate">
                @{user?.username} · {user?.email}
              </p>
            </div>
          </div>

          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-sm font-medium text-zinc-300 hover:text-rose-400 hover:bg-rose-500/10 border border-zinc-800 hover:border-rose-500/30 transition-colors cursor-pointer"
          >
            <LogOut className="h-4 w-4" />
            <span>Đăng xuất</span>
          </button>
        </div>
      </aside>

      {/* Vùng nội dung chính (Sáng nhẹ ban ngày / Đen nhám ban đêm) */}
      <main className="flex-1 min-w-0 p-4 sm:p-6 lg:p-8 max-w-6xl w-full mx-auto">
        <Outlet />
      </main>
    </div>
  );
}
