import { useEffect, useRef, useState } from "react";
import { useChartTheme } from "@/lib/chartTheme";

export interface IntervalRow {
  label: string;
  value: number;
  ci: [number, number] | null;
  /** shown instead of a whisker when ci is null */
  pending?: string | null;
  sub?: string;
  /** "emphasis" draws the row in the accent series and bold; "muted" greys it out */
  tone?: "default" | "emphasis" | "worse" | "muted";
}

/**
 * Forest plot of differences with a zero line. Rows without an interval keep their
 * point estimate (hollow) and print why the interval is withheld, so a missing CI
 * never reads as "no uncertainty".
 */
export function IntervalPlot({
  rows,
  unit = "%p",
  ariaLabel,
  negativeLabel,
  positiveLabel,
  digits = 2,
}: {
  rows: IntervalRow[];
  unit?: string;
  ariaLabel: string;
  negativeLabel?: string;
  positiveLabel?: string;
  digits?: number;
}) {
  const t = useChartTheme();
  const wrap = useRef<HTMLDivElement>(null);
  const [measured, setMeasured] = useState(720);
  useEffect(() => {
    const el = wrap.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([entry]) => setMeasured(Math.round(entry.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  // Draw in real pixels so labels stay legible; below 520px the plot scrolls inside itself.
  const W = Math.max(520, measured || 720);
  const labelW = W < 640 ? 140 : 180;
  const valueW = W < 640 ? 170 : 210;
  const rowH = 46;
  const top = 30;
  const plotL = labelW + 12;
  const plotR = W - valueW;
  const H = top + rows.length * rowH + 30;
  const extent = Math.max(
    0.1,
    ...rows.flatMap((r) => [Math.abs(r.value), ...(r.ci ? r.ci.map(Math.abs) : [])]),
  );
  const lim = niceCeil(extent * 1.1);
  const x = (v: number) => plotL + ((v + lim) / (2 * lim)) * (plotR - plotL);
  const ticks = [-lim, -lim / 2, 0, lim / 2, lim];
  const half = lim / 2;
  const tickDigits = [0, 1, 2, 3].find((d) => Math.abs(Math.round(half * 10 ** d) - half * 10 ** d) < 1e-9) ?? 2;
  const tickFmt = (v: number) => `${v > 0 ? "+" : "−"}${Math.abs(v).toFixed(tickDigits)}`;
  const fmt = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(digits)}`;

  return (
    <div ref={wrap} className="w-full overflow-x-auto">
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} className="block max-w-none" role="img" aria-label={ariaLabel}>
        {negativeLabel && (
          <text x={x(0) - 10} y={14} textAnchor="end" fontSize={12.5} fontWeight={600} fill={t.ink2}>
            ← {negativeLabel}
          </text>
        )}
        {positiveLabel && (
          <text x={x(0) + 10} y={14} fontSize={12.5} fontWeight={600} fill={t.ink2}>
            {positiveLabel} →
          </text>
        )}
        {ticks.map((v) => (
          <g key={v}>
            <line x1={x(v)} x2={x(v)} y1={top - 6} y2={H - 26} stroke={v === 0 ? t.ink2 : t.grid} strokeWidth={v === 0 ? 1.25 : 1} />
            <text x={x(v)} y={H - 10} textAnchor="middle" fontSize={11.5} fill={t.muted} className="tnum">
              {v === 0 ? "0" : tickFmt(v)}
            </text>
          </g>
        ))}
        {rows.map((r, i) => {
          const cy = top + i * rowH + rowH / 2;
          const color = r.tone === "muted" ? t.neutral : r.tone === "worse" ? t.series[1] : t.series[0];
          const strong = r.tone === "emphasis" || r.tone === "worse";
          return (
            <g key={r.label}>
              {strong && <rect x={0} y={cy - rowH / 2 + 3} width={W} height={rowH - 6} rx={3} fill={color} fillOpacity={0.1} />}
              <text x={10} y={cy - (r.sub ? 4 : -4)} fontSize={13.5} fontWeight={strong ? 700 : 600} fill={t.ink}>
                {r.label}
              </text>
              {r.sub && (
                <text x={10} y={cy + 13} fontSize={11.5} fill={t.muted}>
                  {r.sub}
                </text>
              )}
              {r.ci && (
                <g stroke={color} strokeWidth={strong ? 3 : 2} strokeLinecap="round">
                  <line x1={x(r.ci[0])} x2={x(r.ci[1])} y1={cy} y2={cy} />
                  <line x1={x(r.ci[0])} x2={x(r.ci[0])} y1={cy - 7} y2={cy + 7} />
                  <line x1={x(r.ci[1])} x2={x(r.ci[1])} y1={cy - 7} y2={cy + 7} />
                </g>
              )}
              <circle
                cx={x(Math.max(-lim, Math.min(lim, r.value)))}
                cy={cy}
                r={6}
                fill={r.ci ? color : t.surface}
                stroke={r.ci ? t.surface : color}
                strokeWidth={r.ci ? 2 : 2.5}
              >
                <title>{`${r.label}: ${fmt(r.value)}${unit}${r.ci ? ` [${r.ci[0].toFixed(digits)}, ${r.ci[1].toFixed(digits)}]` : r.pending ? ` · ${r.pending}` : ""}`}</title>
              </circle>
              <text x={plotR + 14} y={cy - (r.ci || r.pending ? 3 : -4)} fontSize={13.5} fontWeight={strong ? 800 : 600} fill={t.ink} className="tnum">
                {fmt(r.value)}
                {unit}
              </text>
              {(r.ci || r.pending) && (
                <text x={plotR + 14} y={cy + 14} fontSize={11.5} fill={r.ci ? t.ink2 : t.muted} className="tnum">
                  {r.ci ? `95% [${r.ci[0].toFixed(digits)}, ${r.ci[1].toFixed(digits)}]` : r.pending}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

function niceCeil(v: number) {
  const pow = 10 ** Math.floor(Math.log10(v));
  for (const m of [1, 2, 2.5, 5, 10]) if (m * pow >= v) return m * pow;
  return 10 * pow;
}
