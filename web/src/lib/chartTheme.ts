import { useTheme } from "./theme";

/* Validated with dataviz/scripts/validate_palette.js against #ffffff (light) and #141c25 (dark). */
const LIGHT = {
  surface: "#ffffff",
  ink: "#0e1a2b",
  ink2: "#44505f",
  muted: "#626d7d",
  grid: "#e6eaee",
  axis: "#c5cdd6",
  series: ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"],
  neutral: "#8a95a3",
  ramp: ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"],
  noData: "#eef1f4",
  missing: "#b5bec8",
  lowTrade: "#7d8794",
  selection: "#0e1a2b",
  diverge: { neg: "#2a78d6", mid: "#e6eaee", pos: "#e34948" },
};

const DARK: typeof LIGHT = {
  surface: "#141c25",
  ink: "#e7ecf1",
  ink2: "#a8b3bf",
  muted: "#8693a1",
  grid: "#222c37",
  axis: "#3a4653",
  series: ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181"],
  neutral: "#6c7886",
  ramp: ["#1b324f", "#1c4677", "#225da0", "#3077cc", "#5598e7", "#86b6ef", "#cde2fb"],
  noData: "#1b242e",
  missing: "#465260",
  lowTrade: "#6a7684",
  selection: "#f4f7fa",
  diverge: { neg: "#3987e5", mid: "#2c3743", pos: "#e66767" },
};

export type ChartTheme = typeof LIGHT;

export function useChartTheme(): ChartTheme {
  const { theme } = useTheme();
  return theme === "dark" ? DARK : LIGHT;
}

export function rampColor(t: ChartTheme, position: number) {
  const p = Math.max(0, Math.min(1, position));
  const index = Math.min(t.ramp.length - 1, Math.floor(p * t.ramp.length));
  return t.ramp[index];
}
