import { useEffect, useMemo, useRef, useState } from "react";
import {
  Calendar,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  X,
} from "lucide-react";
import { formatDate, todayIsoDate } from "../lib/format";

export interface DateRangePickerProps {
  dateFrom: string;
  dateTo: string;
  onChange: (nextFrom: string, nextTo: string) => void;
}

type CalendarViewMode = "days" | "months" | "years";

const WEEKDAY_LABELS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];
const MONTH_LABELS = Array.from({ length: 12 }, (_, idx) => `Tháng ${idx + 1}`);

function toIsoDate(year: number, monthIndex0: number, day: number): string {
  const m = String(monthIndex0 + 1).padStart(2, "0");
  const d = String(day).padStart(2, "0");
  return `${year}-${m}-${d}`;
}

function parseYearMonth(iso: string): { year: number; month0: number } | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) {
    return null;
  }
  const [yStr, mStr] = iso.split("-");
  const year = Number(yStr);
  const month0 = Number(mStr) - 1;
  if (Number.isNaN(year) || Number.isNaN(month0) || month0 < 0 || month0 > 11) {
    return null;
  }
  return { year, month0 };
}

/**
 * Ô nút Logo Lịch chọn khoảng ngày 2 chạm kiểu ứng dụng Ngân hàng,
 * đồng bộ cơ chế tách riêng [Tháng 1..Tháng 12] và [Năm] (Bấm Năm -> 12 Tháng -> Ngày).
 */
export function DateRangePicker({
  dateFrom,
  dateTo,
  onChange,
}: DateRangePickerProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const today = todayIsoDate();

  const initialView = useMemo(() => {
    const parsed = parseYearMonth(dateFrom || today);
    if (parsed) return parsed;
    const now = new Date();
    return { year: now.getFullYear(), month0: now.getMonth() };
  }, [dateFrom, today]);

  const [open, setOpen] = useState(false);
  const [viewMode, setViewMode] = useState<CalendarViewMode>("days");
  const [viewYear, setViewYear] = useState(initialView.year);
  const [viewMonth0, setViewMonth0] = useState(initialView.month0);
  const [yearBlockStart, setYearBlockStart] = useState(initialView.year - 4);

  // draftStart != null nghĩa là người dùng đã chạm lần 1, đang chờ chạm lần 2
  const [draftStart, setDraftStart] = useState<string | null>(null);
  const [hoverDate, setHoverDate] = useState<string | null>(null);

  const hasActiveRange = Boolean(dateFrom || dateTo);

  useEffect(() => {
    if (!open) return;

    const handlePointerDown = (event: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
        setDraftStart(null);
        setHoverDate(null);
      }
    };

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        setDraftStart(null);
        setHoverDate(null);
      }
    };

    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  const togglePopover = () => {
    if (!open) {
      const target = parseYearMonth(dateFrom || today);
      const y = target ? target.year : new Date().getFullYear();
      const m0 = target ? target.month0 : new Date().getMonth();
      setViewYear(y);
      setViewMonth0(m0);
      setYearBlockStart(y - 4);
      setViewMode("days");
      setDraftStart(null);
      setHoverDate(null);
      setOpen(true);
    } else {
      setOpen(false);
      setDraftStart(null);
      setHoverDate(null);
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

  const calendarCells = useMemo(() => {
    const firstDayJs = new Date(viewYear, viewMonth0, 1).getDay();
    const leadingBlanks = (firstDayJs + 6) % 7;
    const daysInMonth = new Date(viewYear, viewMonth0 + 1, 0).getDate();

    const cells: Array<{ iso: string; day: number } | null> = [];
    for (let i = 0; i < leadingBlanks; i++) {
      cells.push(null);
    }
    for (let day = 1; day <= daysInMonth; day++) {
      cells.push({
        day,
        iso: toIsoDate(viewYear, viewMonth0, day),
      });
    }
    return cells;
  }, [viewYear, viewMonth0]);

  const yearOptions = useMemo(
    () => Array.from({ length: 12 }, (_, idx) => yearBlockStart + idx),
    [yearBlockStart]
  );

  const previewRange = useMemo(() => {
    if (draftStart) {
      const endCandidate = hoverDate || draftStart;
      return draftStart <= endCandidate
        ? { start: draftStart, end: endCandidate }
        : { start: endCandidate, end: draftStart };
    }
    if (dateFrom && dateTo) {
      return dateFrom <= dateTo
        ? { start: dateFrom, end: dateTo }
        : { start: dateTo, end: dateFrom };
    }
    if (dateFrom) {
      return { start: dateFrom, end: dateFrom };
    }
    if (dateTo) {
      return { start: dateTo, end: dateTo };
    }
    return null;
  }, [draftStart, hoverDate, dateFrom, dateTo]);

  const handleDayClick = (clickedIso: string) => {
    if (!draftStart) {
      setDraftStart(clickedIso);
      setHoverDate(clickedIso);
      return;
    }

    const [finalFrom, finalTo] =
      draftStart <= clickedIso
        ? [draftStart, clickedIso]
        : [clickedIso, draftStart];

    onChange(finalFrom, finalTo);
    setDraftStart(null);
    setHoverDate(null);
    setOpen(false);
  };

  const applyQuickPreset = (daysBack: number | "this_month") => {
    const now = new Date();
    const endIso = toIsoDate(now.getFullYear(), now.getMonth(), now.getDate());
    let startIso = endIso;

    if (daysBack === "this_month") {
      startIso = toIsoDate(now.getFullYear(), now.getMonth(), 1);
    } else if (daysBack > 0) {
      const past = new Date(now);
      past.setDate(now.getDate() - daysBack);
      startIso = toIsoDate(past.getFullYear(), past.getMonth(), past.getDate());
    }

    onChange(startIso, endIso);
    setDraftStart(null);
    setHoverDate(null);
    setOpen(false);
  };

  const handleClearRange = () => {
    onChange("", "");
    setDraftStart(null);
    setHoverDate(null);
    setOpen(false);
  };

  const tooltipText = hasActiveRange
    ? `Đang lọc ngày: ${dateFrom ? formatDate(dateFrom) : "..."} → ${
        dateTo ? formatDate(dateTo) : "..."
      }`
    : "Chọn khoảng ngày giao dịch (bấm 2 lần để chọn Từ ngày - Đến ngày)";

  return (
    <div ref={containerRef} className="relative shrink-0">
      <button
        type="button"
        onClick={togglePopover}
        title={tooltipText}
        aria-label={tooltipText}
        className={`relative h-[38px] w-[38px] inline-flex items-center justify-center rounded-xl border transition-colors cursor-pointer ${
          hasActiveRange || open
            ? "border-amber-400 bg-amber-500/10 text-amber-700 dark:text-amber-300 hover:bg-amber-500/20"
            : "border-zinc-300 dark:border-zinc-700 bg-white dark:bg-[#12141A] text-zinc-600 dark:text-zinc-300 hover:border-amber-400 hover:text-amber-600 dark:hover:text-amber-300"
        }`}
      >
        <Calendar className="h-4 w-4" />
        {hasActiveRange && (
          <span className="absolute -top-1 -right-1 h-2.5 w-2.5 rounded-full bg-[#F5B800] ring-2 ring-white dark:ring-[#181B22]" />
        )}
      </button>

      {open && (
        <div className="absolute left-0 top-[calc(100%+8px)] z-30 w-[304px] sm:w-[316px] rounded-2xl bg-white dark:bg-[#181B22] border border-zinc-200 dark:border-[#2A2F3A] shadow-xl p-4 select-none">
          {/* Thanh trạng thái hướng dẫn 2 bước chọn */}
          <div className="mb-3 rounded-xl bg-zinc-50 dark:bg-[#12141A] border border-zinc-200/80 dark:border-zinc-800 px-3 py-2">
            {draftStart ? (
              <p className="text-xs font-semibold text-amber-600 dark:text-amber-400">
                Từ {formatDate(draftStart)} — bấm ngày thứ 2 để chốt
              </p>
            ) : hasActiveRange ? (
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-semibold text-zinc-800 dark:text-zinc-200 truncate">
                  {dateFrom ? formatDate(dateFrom) : "..."} →{" "}
                  {dateTo ? formatDate(dateTo) : "..."}
                </p>
                <button
                  type="button"
                  onClick={handleClearRange}
                  title="Xóa lọc ngày"
                  className="text-zinc-400 hover:text-rose-500 cursor-pointer shrink-0"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                Chạm lần 1 chọn <span className="font-semibold">Từ ngày</span>, chạm
                lần 2 chọn <span className="font-semibold">Đến ngày</span>
              </p>
            )}
          </div>

          {/* Điều hướng tách riêng [Tháng 1..12] và [Năm] */}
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
                className="h-7 w-7 inline-flex items-center justify-center rounded-lg border border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 cursor-pointer"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={handleStepNext}
                className="h-7 w-7 inline-flex items-center justify-center rounded-lg border border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 cursor-pointer"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>

          {viewMode === "years" && (
            <div>
              <p className="text-[11px] font-semibold text-zinc-400 dark:text-zinc-500 mb-2">
                Chọn năm ({yearOptions[0]} – {yearOptions[yearOptions.length - 1]})
              </p>
              <div className="grid grid-cols-3 gap-2">
                {yearOptions.map((yr) => (
                  <button
                    key={yr}
                    type="button"
                    onClick={() => {
                      setViewYear(yr);
                      setViewMode("months");
                    }}
                    className={`py-2.5 rounded-xl text-xs font-bold border transition-colors cursor-pointer ${
                      yr === viewYear
                        ? "bg-[#F5B800] border-[#F5B800] text-[#111318]"
                        : "bg-zinc-50/70 dark:bg-[#12141A] border-zinc-200/80 dark:border-zinc-800 text-zinc-700 dark:text-zinc-200 hover:border-amber-400 hover:text-amber-600 dark:hover:text-amber-300"
                    }`}
                  >
                    {yr}
                  </button>
                ))}
              </div>
            </div>
          )}

          {viewMode === "months" && (
            <div>
              <p className="text-[11px] font-semibold text-zinc-400 dark:text-zinc-500 mb-2">
                Chọn tháng trong năm {viewYear}
              </p>
              <div className="grid grid-cols-3 gap-2">
                {MONTH_LABELS.map((label, mIdx) => (
                  <button
                    key={label}
                    type="button"
                    onClick={() => {
                      setViewMonth0(mIdx);
                      setViewMode("days");
                    }}
                    className={`py-2.5 rounded-xl text-xs font-bold border transition-colors cursor-pointer ${
                      mIdx === viewMonth0
                        ? "bg-[#F5B800] border-[#F5B800] text-[#111318]"
                        : "bg-zinc-50/70 dark:bg-[#12141A] border-zinc-200/80 dark:border-zinc-800 text-zinc-700 dark:text-zinc-200 hover:border-amber-400 hover:text-amber-600 dark:hover:text-amber-300"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {viewMode === "days" && (
            <>
              <div className="grid grid-cols-7 gap-1 mb-1 text-center">
                {WEEKDAY_LABELS.map((label) => (
                  <span
                    key={label}
                    className="text-[11px] font-semibold text-zinc-400 dark:text-zinc-500 py-1"
                  >
                    {label}
                  </span>
                ))}
              </div>

              <div
                className="grid grid-cols-7 gap-y-1"
                onMouseLeave={() => {
                  if (draftStart) setHoverDate(draftStart);
                }}
              >
                {calendarCells.map((cell, idx) => {
                  if (!cell) {
                    return <div key={`blank-${idx}`} className="h-9" />;
                  }

                  const isStart = previewRange?.start === cell.iso;
                  const isEnd = previewRange?.end === cell.iso;
                  const isBetween =
                    previewRange !== null &&
                    cell.iso > previewRange.start &&
                    cell.iso < previewRange.end;
                  const isToday = cell.iso === today;

                  let cellClasses =
                    "text-zinc-700 dark:text-zinc-200 hover:bg-amber-500/15 hover:text-amber-700 dark:hover:text-amber-300 rounded-lg";

                  if (isStart || isEnd) {
                    cellClasses =
                      "bg-[#F5B800] text-[#111318] font-bold rounded-lg shadow-xs";
                  } else if (isBetween) {
                    cellClasses =
                      "bg-[#F5B800]/15 text-amber-800 dark:text-amber-200 font-medium rounded-none";
                  } else if (isToday) {
                    cellClasses =
                      "text-amber-600 dark:text-amber-400 font-bold ring-1 ring-amber-400/60 rounded-lg hover:bg-amber-500/15";
                  }

                  return (
                    <button
                      key={cell.iso}
                      type="button"
                      onClick={() => handleDayClick(cell.iso)}
                      onMouseEnter={() => {
                        if (draftStart) setHoverDate(cell.iso);
                      }}
                      className={`h-9 w-full text-xs inline-flex items-center justify-center transition-colors cursor-pointer ${cellClasses}`}
                    >
                      {cell.day}
                    </button>
                  );
                })}
              </div>
            </>
          )}

          {/* Phím chọn nhanh chuẩn App Ngân hàng */}
          <div className="mt-3 pt-3 border-t border-zinc-100 dark:border-zinc-800 flex items-center justify-between gap-1.5">
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => applyQuickPreset(0)}
                className="px-2 py-1 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-amber-500/15 text-[11px] font-medium text-zinc-700 dark:text-zinc-300 hover:text-amber-700 dark:hover:text-amber-300 cursor-pointer"
              >
                Hôm nay
              </button>
              <button
                type="button"
                onClick={() => applyQuickPreset(6)}
                className="px-2 py-1 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-amber-500/15 text-[11px] font-medium text-zinc-700 dark:text-zinc-300 hover:text-amber-700 dark:hover:text-amber-300 cursor-pointer"
              >
                7 ngày
              </button>
              <button
                type="button"
                onClick={() => applyQuickPreset("this_month")}
                className="px-2 py-1 rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-amber-500/15 text-[11px] font-medium text-zinc-700 dark:text-zinc-300 hover:text-amber-700 dark:hover:text-amber-300 cursor-pointer"
              >
                Tháng này
              </button>
            </div>

            {hasActiveRange && (
              <button
                type="button"
                onClick={handleClearRange}
                className="px-2 py-1 rounded-lg text-[11px] font-semibold text-rose-600 dark:text-rose-400 hover:bg-rose-500/10 cursor-pointer"
              >
                Bỏ lọc
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
