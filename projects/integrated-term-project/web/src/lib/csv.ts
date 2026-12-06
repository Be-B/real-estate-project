/** Mirrors housing_workbench.artifacts.csv_for_download: metadata columns + formula guard + BOM. */
export interface CsvMeta {
  is_demo: boolean;
  run_id: string;
}

const FORMULA_PREFIX = ["=", "+", "-", "@", "\t", "\r"];

function cell(value: unknown): string {
  if (value === null || value === undefined) return "";
  let text = typeof value === "number" ? (Number.isFinite(value) ? String(value) : "") : String(value);
  if (typeof value === "string" && FORMULA_PREFIX.some((p) => text.startsWith(p))) text = "'" + text;
  return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export function toCsv(rows: Record<string, unknown>[], meta: CsvMeta): string {
  const extra: Record<string, unknown> = {
    is_demo: meta.is_demo ? "True" : "False",
    run_id: meta.run_id,
    price_unit: "만원/㎡",
    ratio_unit: "0..1",
    rate_unit: "%",
    return_unit: "% (변동률), %p (예측 오차)",
    data_notice: meta.is_demo ? "합성 예시: 실제 관측·학습 결과 아님" : "출처와 실행 manifest를 함께 확인하세요",
  };
  const columns = rows.length ? Object.keys(rows[0]) : [];
  const header = [...columns, ...Object.keys(extra)];
  const lines = [header.map(cell).join(",")];
  for (const row of rows) {
    lines.push([...columns.map((c) => cell(row[c])), ...Object.values(extra).map(cell)].join(","));
  }
  return "﻿" + lines.join("\r\n") + "\r\n";
}

export function downloadText(filename: string, text: string, mime = "text/csv;charset=utf-8") {
  const blob = new Blob([text], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
