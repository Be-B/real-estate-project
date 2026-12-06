import { useTheme } from "./theme";

/*
 * Record-paper chart theme. Han-river teal leads (data, "better" side), ochre is the
 * contrasting/"worse" side, never red: 인주 red is reserved for verdict seals.
 * Categorical slots validated with dataviz/scripts/validate_palette.js
 * (light vs #ffffff, dark vs #182026: lightness band, chroma floor, CVD ΔE ≥ 13.7, contrast ≥ 3:1).
 */
const LIGHT = {
  surface: "#ffffff",
  ink: "#1f2a33",
  ink2: "#3f4b54",
  muted: "#5b6770",
  grid: "#e5e9e7",
  axis: "#b3bcb9",
  /* teal, ochre, indigo, olive, plum — fixed order, never cycled by rank */
  series: ["#00839c", "#c8741a", "#5a5fb8", "#6c8f22", "#a8558f"],
  neutral: "#86918e",
  ramp: ["#d5ecef", "#a7d6de", "#74bccb", "#3f9fb3", "#1a8198", "#0f6378", "#0a4656"],
  noData: "#eef1f0",
  missing: "#b3bcb9",
  lowTrade: "#7b8784",
  selection: "#1f2a33",
  diverge: { neg: "#00839c", mid: "#e3e7e6", pos: "#c8741a" },
};

const DARK: typeof LIGHT = {
  surface: "#182026",
  ink: "#e6ebe9",
  ink2: "#b9c3c0",
  muted: "#93a09d",
  grid: "#26313a",
  axis: "#3d4a52",
  series: ["#1f9db3", "#cc8126", "#7b83d9", "#80a03c", "#c477ad"],
  neutral: "#6f7c79",
  ramp: ["#163a44", "#1a5161", "#1f6a7e", "#2a879c", "#4aa6b9", "#82c4d1", "#c6e6ec"],
  noData: "#1f2930",
  missing: "#4a5860",
  lowTrade: "#6c7976",
  selection: "#f3f6f5",
  diverge: { neg: "#1f9db3", mid: "#2b353c", pos: "#cc8126" },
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
