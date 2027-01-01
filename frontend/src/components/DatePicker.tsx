import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Calendar, ChevronDown, ChevronLeft, ChevronRight } from "lucide-react";
import { formatDate, todayIsoDate } from "../lib/format";

export interface DatePickerProps {
  value: string;
  onChange: (nextIsoDate: string) => void;
  required?: boolean;
  placeholder?: string;
  className?: string;
}

type CalendarViewMode = "days" | "months" | "years";

const WEEKDAY_LABELS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];
const MONTH_LABELS = Array.from({ length: 12 }, (_, idx) => `Tháng ${idx + 1}`);

function toIsoDate(year: number, month0: number, day: number): string {
  const m = String(month0 + 1).padStart(2, "0");
  const d = String(day).padStart(2, "0");
  return `${year}-${m}-${d}`;
}

function parseIsoParts(
  iso: string
): { year: number; month0: number; day: number } | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) {
    return null;
  }
  const [yStr, mStr, dStr] = iso.split("-");
  const year = Number(yStr);
  const month0 = Number(mStr) - 1;
  const day = Number(dStr);
  if (
    Number.isNaN(year) ||
    Number.isNaN(month0) ||
    Number.isNaN(day) ||
    month0 < 0 ||
    month0 > 11 ||
    day < 1 ||
    day > 31
  ) {
    return null;
  }
  return { year, month0, day };
}

/**
 * Ô chọn ngày riêng của LYM thay thế hoàn toàn <input type="date"> mặc định của trình duyệt:
 * - Tách riêng 2 nút [Tháng 1..Tháng 12] và [Năm]
 * - Bấm Năm -> chọn Năm -> mở lưới 12 Tháng (Tháng 1 -> Tháng 12) -> chọn Tháng -> mở bảng Ngày
 */
export function DatePicker({
  value,
  onChange,
  required = false,
  placeholder = "Chọn ngày (dd/mm/yyyy)",
  className = "",
}: DatePickerProps) {
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const popoverRef = useRef<HTMLDivElement | null>(null);
  const today = todayIsoDate();

  const initialAnchor = useMemo(() => {
    const parsed = parseIsoParts(value || today);
    if (parsed) return { year: parsed.year, month0: parsed.month0 };
    const now = new Date();
    return { year: now.getFullYear(), month0: now.getMonth() };
  }, [value, today]);

  const [open, setOpen] = useState(false);
  const [viewMode, setViewMode] = useState<CalendarViewMode>("days");
  const [viewYear, setViewYear] = useState(initialAnchor.year);
  const [viewMonth0, setViewMonth0] = useState(initialAnchor.month0);
  const [yearBlockStart, setYearBlockStart] = useState(
    initialAnchor.year - 4
  );
  const [coords, setCoords] = useState<{
    top?: number;
    bottom?: number;
    left: number;
  }>({ top: 0, left: 0 });

  const updatePopoverPosition = useCallback(() => {
    const el = triggerRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const popWidth = 304;
    const estimatedHeight = 336;

    let left = rect.left;
    if (left + popWidth > window.innerWidth - 12) {
      left = Math.max(12, rect.right - popWidth);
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
    if (!open) return;
    updatePopoverPosition();
  }, [open, viewMode, updatePopoverPosition]);

  useEffect(() => {
    if (!open) return;

    const handlePointerDown = (event: MouseEvent) => {
      const target = event.target as Node;
      if (
        triggerRef.current?.contains(target) ||
        popoverRef.current?.contains(target)
      ) {
        return;
      }
      setOpen(false);
    };

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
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
  }, [open, updatePopoverPosition]);

  const toggleOpen = () => {
    if (!open) {
      const anchor = parseIsoParts(value || today);
      const y = anchor ? anchor.year : new Date().getFullYear();
      const m0 = anchor ? anchor.month0 : new Date().getMonth();
      setViewYear(y);
      setViewMonth0(m0);
      setYearBlockStart(y - 4);
      setViewMode("days");
      setOpen(true);
    } else {
      setOpen(false);
    }
  };

  const handleStepPrev = () => {
    if (viewMode === "days") {
      if (viewMonth0 === 0) {
        setViewMonth0(11);
        setViewYear((y) => y - 1);
      } else {
        setViewMonth0((m) => m - 1);
      }
    } else if (viewMode === "months") {
      setViewYear((y) => y - 1);
    } else {
      setYearBlockStart((s) => s - 12);
    }
  };

  const handleStepNext = () => {
    if (viewMode === "days") {
      if (viewMonth0 === 11) {
        setViewMonth0(0);
        setViewYear((y) => y + 1);
      } else {
        setViewMonth0((m) => m + 1);
      }
    } else if (viewMode === "months") {
      setViewYear((y) => y + 1);
    } else {
      setYearBlockStart((s) => s + 12);
    }
  };

  // Lưới 42 ô (6 hàng x 7 cột, Thứ 2 đầu tuần) bao gồm ngày đệm đầu/cuối tháng
  const dayCells = useMemo(() => {
    const firstDayJs = new Date(viewYear, viewMonth0, 1).getDay();
    const leadingCount = (firstDayJs + 6) % 7;
    const daysInCurrent = new Date(viewYear, viewMonth0 + 1, 0).getDate();

    const prevYear = viewMonth0 === 0 ? viewYear - 1 : viewYear;
    const prevMonth0 = viewMonth0 === 0 ? 11 : viewMonth0 - 1;
    const daysInPrev = new Date(prevYear, prevMonth0 + 1, 0).getDate();

    const nextYear = viewMonth0 === 11 ? viewYear + 1 : viewYear;
    const nextMonth0 = viewMonth0 === 11 ? 0 : viewMonth0 + 1;

    const cells: Array<{
      iso: string;
      day: number;
      inCurrentMonth: boolean;
    }> = [];

    for (let i = leadingCount - 1; i >= 0; i--) {
      const d = daysInPrev - i;
      cells.push({
        day: d,
        iso: toIsoDate(prevYear, prevMonth0, d),
        inCurrentMonth: false,
      });
    }

    for (let d = 1; d <= daysInCurrent; d++) {
      cells.push({
        day: d,
        iso: toIsoDate(viewYear, viewMonth0, d),
        inCurrentMonth: true,
      });
    }

    let nextDay = 1;
    while (cells.length < 42) {
      cells.push({
        day: nextDay,
        iso: toIsoDate(nextYear, nextMonth0, nextDay),
        inCurrentMonth: false,
      });
      nextDay += 1;
    }

    return cells;
  }, [viewYear, viewMonth0]);

  const yearOptions = useMemo(
    () => Array.from({ length: 12 }, (_, idx) => yearBlockStart + idx),
    [yearBlockStart]
  );

  const handlePickYear = (pickedYear: number) => {
    setViewYear(pickedYear);
    // Chọn Năm xong -> chuyển sang lưới 12 Tháng (Tháng 1 -> Tháng 12)
    setViewMode("months");
  };

  const handlePickMonth = (pickedMonth0: number) => {
    setViewMonth0(pickedMonth0);
    // Chọn Tháng xong -> mở bảng Ngày của tháng đó
    setViewMode("days");
  };

  const handlePickDay = (iso: string) => {
    onChange(iso);
    setOpen(false);
  };

  const handlePickToday = () => {
    onChange(today);
    setOpen(false);
  };

  const handleClear = () => {
    onChange("");
    setOpen(false);
  };

  return (
    <div className="relative">
      {/* Input ẩn hỗ trợ kiểm tra required chuẩn HTML5 form */}
      {required && (
        <input
          tabIndex={-1}
          aria-hidden="true"
          required
          value={value}
          onChange={() => {}}
          className="sr-only pointer-events-none"
        />
      )}

      <button
        ref={triggerRef}
        type="button"
        onClick={toggleOpen}
        className={`flex items-center justify-between gap-2 text-left cursor-pointer ${className} ${
          open ? "border-amber-500 ring-2 ring-amber-500/20" : ""
        }`}
      >
        <span
          className={
            value
              ? "text-zinc-900 dark:text-zinc-100"
              : "text-zinc-400 dark:text-zinc-500"
          }
        >
          {value ? formatDate(value) : placeholder}
        </span>
        <Calendar className="h-4 w-4 text-zinc-400 dark:text-zinc-400 shrink-0" />
      </button>

      {open &&
        createPortal(
          <div
            ref={popoverRef}
            style={{
              position: "fixed",
              top: coords.top,
              bottom: coords.bottom,
              left: coords.left,
              zIndex: 9999,
            }}
            className="w-[304px] rounded-2xl bg-white dark:bg-[#181B22] border border-zinc-200 dark:border-[#2A2F3A] shadow-2xl p-4 select-none"
          >
            {/* Thanh điều hướng tách riêng 2 nút [Tháng 1..12] và [Năm] */}
            <div className="flex items-center justify-between gap-1.5 mb-3">
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() =>
                    setViewMode((prev) =>
                      prev === "months" ? "days" : "months"
                    )
                  }
                  className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-bold border transition-colors cursor-pointer ${
                    viewMode === "months"
                      ? "bg-[#F5B800] border-[#F5B800] text-[#111318]"
                      : "bg-zinc-50 dark:bg-[#12141A] border-zinc-200 dark:border-zinc-700 text-zinc-800 dark:text-zinc-100 hover:border-amber-400"
                  }`}
                >
                  {MONTH_LABELS[viewMonth0]}
                  <ChevronDown className="h-3.5 w-3.5 opacity-75" />
                </button>

                <button
                  type="button"
                  onClick={() => {
                    if (viewMode === "years") {
                      setViewMode("days");
                    } else {
                      setYearBlockStart(viewYear - 4);
                      setViewMode("years");
                    }
                  }}
                  className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-bold border transition-colors cursor-pointer ${
                    viewMode === "years"
                      ? "bg-[#F5B800] border-[#F5B800] text-[#111318]"
                      : "bg-zinc-50 dark:bg-[#12141A] border-zinc-200 dark:border-zinc-700 text-zinc-800 dark:text-zinc-100 hover:border-amber-400"
                  }`}
                >
                  {viewYear}
                  <ChevronDown className="h-3.5 w-3.5 opacity-75" />
                </button>
              </div>

              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={handleStepPrev}
                  title={
                    viewMode === "days"
                      ? "Tháng trước"
                      : viewMode === "months"
                      ? "Năm trước"
                      : "12 năm trước"
                  }
                  className="h-7 w-7 inline-flex items-center justify-center rounded-lg border border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 cursor-pointer"
                >
                  <ChevronLeft className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={handleStepNext}
                  title={
                    viewMode === "days"
                      ? "Tháng sau"
                      : viewMode === "months"
                      ? "Năm sau"
                      : "12 năm sau"
                  }
                  className="h-7 w-7 inline-flex items-center justify-center rounded-lg border border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 cursor-pointer"
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            </div>

            {/* CẤP 1: Lưới chọn NĂM -> bấm Năm sẽ nhảy sang lưới 12 Tháng */}
            {viewMode === "years" && (
              <div>
                <p className="text-[11px] font-semibold text-zinc-400 dark:text-zinc-500 mb-2">
                  Chọn năm ({yearOptions[0]} – {yearOptions[yearOptions.length - 1]})
                </p>
                <div className="grid grid-cols-3 gap-2">
                  {yearOptions.map((yr) => {
                    const isCurrent = yr === viewYear;
                    return (
                      <button
                        key={yr}
                        type="button"
                        onClick={() => handlePickYear(yr)}
                        className={`py-2.5 rounded-xl text-xs font-bold border transition-colors cursor-pointer ${
                          isCurrent
                            ? "bg-[#F5B800] border-[#F5B800] text-[#111318] shadow-xs"
                            : "bg-zinc-50/70 dark:bg-[#12141A] border-zinc-200/80 dark:border-zinc-800 text-zinc-700 dark:text-zinc-200 hover:border-amber-400 hover:text-amber-600 dark:hover:text-amber-300"
                        }`}
                      >
                        {yr}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {/* CẤP 2: Lưới chọn 12 THÁNG (Tháng 1 -> Tháng 12) -> bấm Tháng mở bảng Ngày */}
            {viewMode === "months" && (
              <div>
                <p className="text-[11px] font-semibold text-zinc-400 dark:text-zinc-500 mb-2">
                  Chọn tháng trong năm {viewYear}
                </p>
                <div className="grid grid-cols-3 gap-2">
                  {MONTH_LABELS.map((label, mIdx) => {
                    const isCurrent = mIdx === viewMonth0;
                    return (
                      <button
                        key={label}
                        type="button"
                        onClick={() => handlePickMonth(mIdx)}
                        className={`py-2.5 rounded-xl text-xs font-bold border transition-colors cursor-pointer ${
                          isCurrent
                            ? "bg-[#F5B800] border-[#F5B800] text-[#111318] shadow-xs"
                            : "bg-zinc-50/70 dark:bg-[#12141A] border-zinc-200/80 dark:border-zinc-800 text-zinc-700 dark:text-zinc-200 hover:border-amber-400 hover:text-amber-600 dark:hover:text-amber-300"
                        }`}
                      >
                        {label}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {/* CẤP 3: Bảng chọn NGÀY trong tháng */}
            {viewMode === "days" && (
              <>
                <div className="grid grid-cols-7 gap-1 mb-1 text-center">
                  {WEEKDAY_LABELS.map((wd) => (
                    <span
                      key={wd}
                      className="text-[11px] font-semibold text-zinc-400 dark:text-zinc-500 py-1"
                    >
                      {wd}
                    </span>
                  ))}
                </div>

                <div className="grid grid-cols-7 gap-1">
                  {dayCells.map((cell) => {
                    const isSelected = cell.iso === value;
                    const isToday = cell.iso === today;

                    let btnClass = cell.inCurrentMonth
                      ? "text-zinc-800 dark:text-zinc-200 hover:bg-amber-500/15 hover:text-amber-700 dark:hover:text-amber-300"
                      : "text-zinc-300 dark:text-zinc-600 hover:bg-zinc-100 dark:hover:bg-zinc-800";

                    if (isSelected) {
                      btnClass =
                        "bg-[#F5B800] text-[#111318] font-extrabold shadow-xs";
                    } else if (isToday) {
                      btnClass =
                        "text-amber-600 dark:text-amber-400 font-bold ring-1 ring-amber-400/60 hover:bg-amber-500/15";
                    }

                    return (
                      <button
                        key={cell.iso}
                        type="button"
                        onClick={() => handlePickDay(cell.iso)}
                        className={`h-8.5 w-full rounded-lg text-xs inline-flex items-center justify-center transition-colors cursor-pointer ${btnClass}`}
                      >
                        {cell.day}
                      </button>
                    );
                  })}
                </div>
              </>
            )}

            {/* Chân bảng lịch: Xóa (nếu không bắt buộc) & Hôm nay */}
            <div className="mt-3 pt-2.5 border-t border-zinc-100 dark:border-zinc-800 flex items-center justify-between">
              {!required ? (
                <button
                  type="button"
                  onClick={handleClear}
                  className="text-xs font-semibold text-zinc-500 dark:text-zinc-400 hover:text-rose-600 dark:hover:text-rose-400 cursor-pointer"
                >
                  Xóa
                </button>
              ) : (
                <span />
              )}

              <button
                type="button"
                onClick={handlePickToday}
                className="text-xs font-bold text-amber-600 dark:text-amber-400 hover:text-amber-700 dark:hover:text-amber-300 cursor-pointer"
              >
                Hôm nay
              </button>
            </div>
          </div>,
          document.body
        )}
    </div>
  );
}
