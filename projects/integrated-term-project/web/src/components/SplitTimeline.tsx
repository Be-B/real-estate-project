import { useChartTheme } from "@/lib/chartTheme";
import { monthLabel } from "@/lib/format";

interface Band {
  label: string;
  start: string;
  end: string;
  kind: "train" | "gap" | "test" | "fold";
  note?: string;
}

const toIndex = (m: string) => {
  const [y, mo] = m.split("-").map(Number);
  return y * 12 + (mo - 1);
};

/**
 * Time-split diagram: training window, 24-month purge gap, holdout, rolling folds.
 * Encodes the leakage rule that a slide has to explain in words.
 */
export function SplitTimeline({ first, last, rows }: { first: string; last: string; rows: { title: string; bands: Band[] }[] }) {
  const t = useChartTheme();
  const lo = toIndex(first);
  const hi = toIndex(last) + 1;
  const W = 900;
  const labelW = 150;
  const rowH = 34;
  const top = 24;
  const H = top + rows.length * rowH + 8;
  const x = (m: string, end = false) => labelW + ((toIndex(m) + (end ? 1 : 0) - lo) / (hi - lo)) * (W - labelW - 8);
  const fill = (k: Band["kind"]) =>
    k === "train" ? t.series[0] : k === "test" ? t.series[1] : k === "fold" ? t.series[2] : t.grid;
  const years: number[] = [];
  for (let y = Math.ceil(lo / 12); y * 12 < hi; y += 2) years.push(y);
  return (
    <div className="w-full overflow-x-auto">
      <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full min-w-[560px]" role="img" aria-label={rows.map((r) => `${r.title}: ${r.bands.map((b) => `${b.label} ${b.start}~${b.end}`).join(", ")}`).join(". ")}>
        {years.map((y) => {
          const xx = labelW + ((y * 12 - lo) / (hi - lo)) * (W - labelW - 8);
          return (
            <g key={y}>
              <line x1={xx} x2={xx} y1={top - 6} y2={H - 4} stroke={t.grid} />
              <text x={xx} y={12} fontSize={11} fill={t.muted} textAnchor="middle" className="tnum">
                {y}
              </text>
            </g>
          );
        })}
        {rows.map((r, ri) => {
          const y = top + ri * rowH;
          return (
            <g key={r.title}>
              <text x={0} y={y + 17} fontSize={12.5} fill={t.ink2} fontWeight={500}>
                {r.title}
              </text>
              {r.bands.map((b) => {
                const x1 = x(b.start);
                const x2 = x(b.end, true);
                const w = Math.max(2, x2 - x1);
                return (
                  <g key={b.label + b.start}>
                    <rect x={x1 + 0.75} y={y + 4.75} width={Math.max(1, w - 1.5)} height={rowH - 13.5} rx={3} fill={fill(b.kind)} fillOpacity={b.kind === "gap" ? 1 : 0.26} stroke={b.kind === "gap" ? "none" : fill(b.kind)} strokeWidth={1.5}>
                      <title>{`${b.label}: ${monthLabel(b.start)}–${monthLabel(b.end)}${b.note ? ` · ${b.note}` : ""}`}</title>
                    </rect>
                    {w > 70 && (
                      <text x={x1 + 8} y={y + 19} fontSize={11.5} fill={b.kind === "gap" ? t.ink2 : t.ink} fontWeight={600}>
                        {b.label}
                      </text>
                    )}
                  </g>
                );
              })}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
