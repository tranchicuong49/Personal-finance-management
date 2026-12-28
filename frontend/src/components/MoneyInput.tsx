import { useEffect, useRef, type ChangeEvent } from "react";
import {
  formatMoneyInputDisplay,
  normalizeRawMoneyString,
} from "../lib/format";

interface MoneyInputProps {
  value: string;
  onValueChange: (rawNumeric: string) => void;
  placeholder?: string;
  required?: boolean;
  allowZero?: boolean;
  disabled?: boolean;
  className?: string;
}

/**
 * Ô nhập số tiền tự động tách nhóm 3 chữ số bằng dấu cách khi gõ (ví dụ: 200 000)
 * và trả về chuỗi số thuần ("200000") cho state / API.
 */
export function MoneyInput({
  value,
  onValueChange,
  placeholder = "200 000",
  required = false,
  allowZero = false,
  disabled = false,
  className = "",
}: MoneyInputProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const nextCursorDigitsRef = useRef<number | null>(null);

  const displayValue = formatMoneyInputDisplay(value);

  // Bảo toàn hiệu lực kiểm tra form chuẩn HTML5 (lớn hơn 0 hoặc >= 0)
  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;

    if (!value) {
      el.setCustomValidity(required ? "Vui lòng nhập số tiền." : "");
      return;
    }

    const num = Number(value);
    if (Number.isNaN(num)) {
      el.setCustomValidity("Số tiền không hợp lệ.");
    } else if (!allowZero && num <= 0) {
      el.setCustomValidity("Số tiền phải lớn hơn 0.");
    } else if (allowZero && num < 0) {
      el.setCustomValidity("Số tiền không được âm.");
    } else if (num >= 10000000000000) {
      el.setCustomValidity("Số tiền vượt quá giới hạn cho phép.");
    } else {
      el.setCustomValidity("");
    }
  }, [value, required, allowZero]);

  // Giữ vị trí con trỏ mượt mà khi chuỗi tự chèn/xóa dấu cách ở giữa
  useEffect(() => {
    const targetDigits = nextCursorDigitsRef.current;
    const el = inputRef.current;
    if (targetDigits === null || !el) return;

    nextCursorDigitsRef.current = null;
    let seenDigits = 0;
    let nextPos = displayValue.length;

    if (targetDigits === 0) {
      nextPos = 0;
    } else {
      for (let i = 0; i < displayValue.length; i += 1) {
        const ch = displayValue[i];
        if ((ch >= "0" && ch <= "9") || ch === ".") {
          seenDigits += 1;
          if (seenDigits === targetDigits) {
            nextPos = i + 1;
            break;
          }
        }
      }
    }

    try {
      el.setSelectionRange(nextPos, nextPos);
    } catch {
      // Bỏ qua nếu input không đang focus
    }
  }, [displayValue]);

  const handleChange = (e: ChangeEvent<HTMLInputElement>) => {
    const rawTyped = e.target.value;
    const caret = e.target.selectionStart ?? rawTyped.length;

    // Đếm số lượng chữ số / dấu chấm đứng trước con trỏ hiện tại
    const leftSlice = rawTyped.slice(0, caret);
    let digitCountBeforeCaret = 0;
    for (const ch of leftSlice) {
      if ((ch >= "0" && ch <= "9") || ch === "." || ch === ",") {
        digitCountBeforeCaret += 1;
      }
    }
    nextCursorDigitsRef.current = digitCountBeforeCaret;

    const normalized = normalizeRawMoneyString(rawTyped);
    onValueChange(normalized);
  };

  return (
    <input
      ref={inputRef}
      type="text"
      inputMode="decimal"
      autoComplete="off"
      required={required}
      disabled={disabled}
      value={displayValue}
      onChange={handleChange}
      placeholder={placeholder}
      className={className}
    />
  );
}
