import axios from "axios";

/**
 * Định dạng con số tiền tệ tách nhóm 3 chữ số bằng dấu cách (ví dụ: 200 000, 19 600 000).
 */
export function formatMoneyNumber(amount: string | number): string {
  const num = typeof amount === "string" ? Number(amount) : amount;
  if (Number.isNaN(num) || !Number.isFinite(num)) {
    return "0";
  }

  const sign = num < 0 ? "-" : "";
  const absVal = Math.abs(num);
  const rounded = Math.round(absVal * 100) / 100;
  const isInteger = Math.abs(rounded - Math.trunc(rounded)) < 1e-9;

  if (isInteger) {
    const intPart = Math.trunc(rounded)
      .toString()
      .replace(/\B(?=(\d{3})+(?!\d))/g, " ");
    return `${sign}${intPart}`;
  }

  const [intRaw, fracRaw] = rounded.toFixed(2).split(".");
  const intPart = intRaw.replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  return `${sign}${intPart}.${fracRaw}`;
}

export function formatCurrency(amount: string | number): string {
  return `${formatMoneyNumber(amount)} ₫`;
}

/**
 * Chuẩn hóa chuỗi người dùng đang gõ thành chuỗi số thuần gửi API (ví dụ: "200 000" -> "200000").
 */
export function normalizeRawMoneyString(input: string): string {
  const cleaned = input.replace(/\s+/g, "").replace(/,/g, ".");
  let result = "";
  let hasDot = false;
  let decimals = 0;

  for (const ch of cleaned) {
    if (ch >= "0" && ch <= "9") {
      if (hasDot) {
        if (decimals < 2) {
          result += ch;
          decimals += 1;
        }
      } else {
        result += ch;
      }
    } else if (ch === "." && !hasDot) {
      hasDot = true;
      result += result === "" ? "0." : ".";
    }
  }

  // Loại bỏ các số 0 thừa ở đầu (ví dụ "0500" -> "500", nhưng giữ "0" và "0.5")
  if (result.length > 1 && result.startsWith("0") && !result.startsWith("0.")) {
    result = result.replace(/^0+/, "") || "0";
  }

  return result;
}

/**
 * Hiển thị chuỗi số thuần sang dạng nhóm 3 số cách nhau bởi dấu cách ngay trong ô input ("200000" -> "200 000").
 */
export function formatMoneyInputDisplay(rawNumeric: string): string {
  if (!rawNumeric) {
    return "";
  }
  const normalized = normalizeRawMoneyString(rawNumeric);
  if (!normalized) {
    return "";
  }
  const [intPart, fracPart] = normalized.split(".");
  const groupedInt = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  return fracPart !== undefined ? `${groupedInt}.${fracPart}` : groupedInt;
}

export function formatDate(isoDate: string): string {
  if (!isoDate) return "";
  const parts = isoDate.slice(0, 10).split("-");
  if (parts.length === 3) {
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  }
  return new Date(isoDate).toLocaleDateString("vi-VN");
}

export function todayIsoDate(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function extractErrorMessage(
  error: unknown,
  fallback = "Đã có lỗi xảy ra, vui lòng thử lại."
): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const firstMsg = detail[0]?.msg;
      if (typeof firstMsg === "string") {
        return firstMsg.replace(/^Value error,\s*/i, "");
      }
    }
  }
  if (error instanceof Error && error.message) {
    return error.message;
  }
  return fallback;
}
