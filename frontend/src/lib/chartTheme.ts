import type { CSSProperties } from "react";

/**
 * Bảng màu biểu đồ Fintech Black & Gold thích ứng theo Chế độ Sáng / Tối của LYM.
 * - Mở đầu bằng Vàng Gold thương hiệu, kết hợp các dải màu tương phản rõ ràng cho từng danh mục.
 */
export const LYM_CHART_PALETTE_LIGHT = [
  "#EAB308", // Gold chủ đạo (trên nền sáng có độ đậm vừa đủ không bị chói)
  "#10B981", // Emerald
  "#0EA5E9", // Sky Blue
  "#F97316", // Amber Orange
  "#F43F5E", // Coral Rose
  "#8B5CF6", // Violet
  "#14B8A6", // Teal
  "#64748B", // Slate
];

export const LYM_CHART_PALETTE_DARK = [
  "#FACC15", // Bright Gold nổi bật trên nền đen nhám
  "#34D399", // Soft Emerald
  "#38BDF8", // Bright Sky
  "#FB923C", // Warm Orange
  "#FB7185", // Soft Rose
  "#A78BFA", // Soft Violet
  "#2DD4BF", // Soft Teal
  "#94A3B8", // Cool Silver
];

export function getChartPalette(isDark: boolean): string[] {
  return isDark ? LYM_CHART_PALETTE_DARK : LYM_CHART_PALETTE_LIGHT;
}

export function getCashflowSeriesColors(isDark: boolean) {
  return {
    income: isDark ? "#34D399" : "#10B981",
    expense: isDark ? "#FB7185" : "#E11D48",
    net: isDark ? "#FACC15" : "#D97706",
  };
}

export interface ChartUiTokens {
  pieStroke: string;
  gridStroke: string;
  axisTickFill: string;
  tooltipContentStyle: CSSProperties;
  tooltipLabelStyle: CSSProperties;
  tooltipItemStyle: CSSProperties;
}

export function getChartUiTokens(isDark: boolean): ChartUiTokens {
  if (isDark) {
    return {
      pieStroke: "#181B22",
      gridStroke: "#262A34",
      axisTickFill: "#A1A1AA",
      tooltipContentStyle: {
        backgroundColor: "#1E222B",
        borderColor: "#323846",
        borderRadius: "12px",
        boxShadow: "0 10px 25px -5px rgba(0, 0, 0, 0.5)",
        color: "#F4F4F5",
        fontSize: "12px",
        padding: "8px 12px",
      },
      tooltipLabelStyle: {
        color: "#FACC15",
        fontWeight: 600,
        marginBottom: "2px",
      },
      tooltipItemStyle: {
        color: "#F4F4F5",
        fontWeight: 600,
      },
    };
  }

  return {
    pieStroke: "#FFFFFF",
    gridStroke: "#E4E4E7",
    axisTickFill: "#71717A",
    tooltipContentStyle: {
      backgroundColor: "#181B22",
      borderColor: "#27272A",
      borderRadius: "12px",
      boxShadow: "0 10px 25px -5px rgba(15, 23, 42, 0.2)",
      color: "#FAFAFA",
      fontSize: "12px",
      padding: "8px 12px",
    },
    tooltipLabelStyle: {
      color: "#FACC15",
      fontWeight: 600,
      marginBottom: "2px",
    },
    tooltipItemStyle: {
      color: "#FAFAFA",
      fontWeight: 600,
    },
  };
}
