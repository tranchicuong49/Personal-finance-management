import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { createPortal } from "react-dom";
import { ChevronDown } from "lucide-react";
import {
  CATEGORY_ICON_GROUPS,
  CategoryIcon,
  getCategoryIconOption,
} from "./CategoryIcon";
import { api } from "../lib/api";
import { extractErrorMessage } from "../lib/format";
import type { Category, TransactionType } from "../types/api";

export interface QuickCategoryCreatorProps {
  type: TransactionType;
  onCreated: (newCategory: Category) => void;
  onError: (message: string) => void;
}

/**
 * Thanh tạo nhanh Danh mục ngay bên trong hộp thoại Giao dịch / Ngân sách / Định kỳ,
 * tích hợp sẵn nút chọn biểu tượng 69 Icon theo 8 nhóm (qua Portal không bị cắt bởi thanh cuộn Modal).
 */
export function QuickCategoryCreator({
  type,
  onCreated,
  onError,
}: QuickCategoryCreatorProps) {
  const defaultIconForType = type === "income" ? "banknote" : "utensils";

  const [name, setName] = useState("");
  const [icon, setIcon] = useState(defaultIconForType);
  const [hasCustomPickedIcon, setHasCustomPickedIcon] = useState(false);
  const [creating, setCreating] = useState(false);

  const [pickerOpen, setPickerOpen] = useState(false);
  const [activeGroup, setActiveGroup] = useState<string>("all");
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const popoverRef = useRef<HTMLDivElement | null>(null);
  const [coords, setCoords] = useState<{
    top?: number;
    bottom?: number;
    left: number;
  }>({ top: 0, left: 0 });

  useEffect(() => {
    if (!hasCustomPickedIcon) {
      setIcon(type === "income" ? "banknote" : "utensils");
    }
  }, [type, hasCustomPickedIcon]);

  const updatePopoverPosition = useCallback(() => {
    const el = triggerRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const popWidth = Math.min(340, window.innerWidth - 24);
    const estimatedHeight = 320;

    let left = rect.left;
    if (left + popWidth > window.innerWidth - 12) {
      left = Math.max(12, window.innerWidth - popWidth - 12);
    }

    const spaceBelow = window.innerHeight - rect.bottom;
    const spaceAbove = rect.top;
    if (spaceBelow < estimatedHeight + 12 && spaceAbove > spaceBelow) {
      setCoords({
        bottom: window.innerHeight - rect.top + 6,
        left,
      });
    } else {
      setCoords({
        top: rect.bottom + 6,
        left,
      });
    }
  }, []);

  useLayoutEffect(() => {
    if (!pickerOpen) return;
    updatePopoverPosition();
  }, [pickerOpen, activeGroup, updatePopoverPosition]);

  useEffect(() => {
    if (!pickerOpen) return;

    const handlePointerDown = (event: MouseEvent) => {
      const target = event.target as Node;
      if (
        triggerRef.current?.contains(target) ||
        popoverRef.current?.contains(target)
      ) {
        return;
      }
      setPickerOpen(false);
    };

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setPickerOpen(false);
      }
    };

    const handleReposition = () => updatePopoverPosition();

    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    window.addEventListener("resize", handleReposition);
    window.addEventListener("scroll", handleReposition, true);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("resize", handleReposition);
      window.removeEventListener("scroll", handleReposition, true);
    };
  }, [pickerOpen, updatePopoverPosition]);

  const visibleGroups = useMemo(() => {
    if (activeGroup === "all") {
      return CATEGORY_ICON_GROUPS;
    }
    return CATEGORY_ICON_GROUPS.filter((g) => g.id === activeGroup);
  }, [activeGroup]);

  const selectedIconMeta = getCategoryIconOption(icon);

  const handleCreate = async () => {
    const trimmed = name.trim();
    if (!trimmed) {
      onError("Vui lòng nhập tên danh mục muốn tạo nhanh.");
      return;
    }
    setCreating(true);
    try {
      const res = await api.post<Category>("/categories", {
        name: trimmed,
        type,
        icon,
      });
      setName("");
      setPickerOpen(false);
      onCreated(res.data);
    } catch (err) {
      onError(extractErrorMessage(err, "Không thể tạo nhanh danh mục."));
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="mb-2.5 flex items-center gap-2 rounded-xl bg-amber-500/10 border border-amber-400/30 p-2.5">
      {/* Nút chọn Icon ngay bên trái ô nhập tên */}
      <button
        ref={triggerRef}
        type="button"
        onClick={() => setPickerOpen((prev) => !prev)}
        title={`Chọn icon danh mục (đang chọn: ${selectedIconMeta.label})`}
        className={`h-8 px-2 rounded-lg inline-flex items-center gap-1 border shrink-0 transition-colors cursor-pointer ${
          pickerOpen
            ? "border-[#F5B800] bg-[#F5B800]/20 text-amber-700 dark:text-amber-300"
            : "border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-700 dark:text-zinc-200 hover:border-amber-400"
        }`}
      >
        <CategoryIcon icon={icon} className="h-4 w-4" />
        <ChevronDown className="h-3 w-3 opacity-70" />
      </button>

      <input
        type="text"
        maxLength={100}
        value={name}
        onChange={(e) => setName(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            void handleCreate();
          }
        }}
        placeholder={`Tên danh mục ${
          type === "income" ? "thu nhập" : "chi tiêu"
        } mới...`}
        className="flex-1 min-w-0 h-8 rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-900 dark:text-zinc-100 px-3 text-xs focus:border-amber-500 focus:outline-none"
      />

      <button
        type="button"
        disabled={creating}
        onClick={handleCreate}
        className="h-8 rounded-lg bg-[#F5B800] hover:bg-[#EAB308] disabled:opacity-60 text-[#111318] font-bold px-3 text-xs whitespace-nowrap cursor-pointer"
      >
        {creating ? "Đang tạo..." : "Tạo & chọn"}
      </button>

      {pickerOpen &&
        createPortal(
          <div
            ref={popoverRef}
            style={{
              position: "fixed",
              top: coords.top,
              bottom: coords.bottom,
              left: coords.left,
              zIndex: 10000,
            }}
            className="w-[336px] max-w-[calc(100vw-24px)] rounded-2xl bg-white dark:bg-[#181B22] border border-zinc-200 dark:border-[#2A2F3A] shadow-2xl p-3.5 select-none"
          >
            <div className="flex items-center justify-between gap-2 mb-2">
              <span className="text-xs font-bold text-zinc-800 dark:text-zinc-100">
                Chọn biểu tượng danh mục
              </span>
              <span className="text-[11px] font-semibold text-amber-600 dark:text-amber-400 truncate">
                {selectedIconMeta.label}
              </span>
            </div>

            {/* Thanh lọc nhanh 8 nhóm */}
            <div className="flex flex-wrap gap-1 mb-2.5">
              <button
                type="button"
                onClick={() => setActiveGroup("all")}
                className={`px-2 py-0.5 rounded-md text-[11px] font-semibold transition-colors cursor-pointer ${
                  activeGroup === "all"
                    ? "bg-[#F5B800] text-[#111318]"
                    : "bg-zinc-100 dark:bg-[#12141A] text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100"
                }`}
              >
                Tất cả
              </button>
              {CATEGORY_ICON_GROUPS.map((grp) => (
                <button
                  key={grp.id}
                  type="button"
                  onClick={() => setActiveGroup(grp.id)}
                  className={`px-2 py-0.5 rounded-md text-[11px] font-semibold transition-colors cursor-pointer ${
                    activeGroup === grp.id
                      ? "bg-[#F5B800] text-[#111318]"
                      : "bg-zinc-100 dark:bg-[#12141A] text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100"
                  }`}
                >
                  {grp.shortLabel}
                </button>
              ))}
            </div>

            {/* Lưới 69 icon chia theo nhóm */}
            <div className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-zinc-50/70 dark:bg-[#12141A] p-2.5 max-h-52 overflow-y-auto space-y-3">
              {visibleGroups.map((grp) => (
                <div key={grp.id}>
                  <p className="text-[10px] font-bold uppercase tracking-wide text-zinc-400 dark:text-zinc-500 mb-1.5">
                    {grp.label}
                  </p>
                  <div className="grid grid-cols-8 gap-1">
                    {grp.icons.map((opt) => {
                      const isSelected = icon === opt.key;
                      const OptIcon = opt.Icon;
                      return (
                        <button
                          key={opt.key}
                          type="button"
                          title={opt.label}
                          onClick={() => {
                            setIcon(opt.key);
                            setHasCustomPickedIcon(true);
                            setPickerOpen(false);
                          }}
                          className={`h-8 w-full rounded-lg inline-flex items-center justify-center border transition-all cursor-pointer ${
                            isSelected
                              ? "bg-[#F5B800] border-[#F5B800] text-[#111318] shadow-xs"
                              : "bg-white dark:bg-[#181B22] border-zinc-200/80 dark:border-zinc-800 text-zinc-600 dark:text-zinc-300 hover:border-amber-400 hover:text-amber-600 dark:hover:text-amber-300"
                          }`}
                        >
                          <OptIcon className="h-3.5 w-3.5" />
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          </div>,
          document.body
        )}
    </div>
  );
}
