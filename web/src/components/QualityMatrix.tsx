import { useMemo, useState } from "react";
import { useChartTheme } from "@/lib/chartTheme";
import type { PanelData } from "@/lib/data";
import { monthLabel } from "@/lib/format";

export interface MatrixClass {
  key: string;
  label: string;
  color: string;
}

/**
 * District x month status grid. One cell per 구·월, classes are categorical states,
 * with a legend and counts so colour is never the only channel.
 */
export function QualityMatrix({
  panel,
  classify,
  classes,
  selectedGu,
  ariaLabel,
}: {
  panel: PanelData;
  classify: (gi: number, mi: number) => string;
  classes: MatrixClass[];
  selectedGu?: string;
  ariaLabel: string;
}) {
  const t = useChartTheme();
  const [hover, setHover] = useState<{ gi: number; mi: number } | null>(null);
  const cell = 6;
  const cellH = 11;
  const gap = 1;
  const labelW = 74;
  const topH = 18;
  const cols = panel.months.length;
  const rows = panel.districts.length;
  const width = labelW + cols * (cell + gap);
  const height = topH + rows * (cellH + gap) + 2;
  const colorOf = useMemo(() => new Map(classes.map((c) => [c.key, c.color])), [classes]);
  const grid = useMemo(() => panel.districts.map((_, gi) => panel.months.map((_, mi) => classify(gi, mi))), [panel, classify]);
  const counts = useMemo(() => {
    const out = new Map<string, number>();
    for (const row of grid) for (const k of row) out.set(k, (out.get(k) ?? 0) + 1);
    return out;
  }, [grid]);
  const yearTicks = panel.months.map((m, i) => [m, i] as const).filter(([m]) => m.endsWith("-01"));

  return (
    <div>
      <ul className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-ink-2">
        {classes.map((c) => (
          <li key={c.key} className="flex items-center gap-1.5">
            <span className="inline-block size-3 rounded-[2px]" style={{ background: c.color }} aria-hidden />
            {c.label}
            <span className="tnum text-muted">{(counts.get(c.key) ?? 0).toLocaleString("ko-KR")}</span>
          </li>
        ))}
      </ul>
      <div className="relative">
        <svg viewBox={`0 0 ${width} ${height}`} className="block h-auto w-full" role="img" aria-label={ariaLabel} onPointerLeave={() => setHover(null)}>
          {yearTicks.map(([m, i]) => (
            <text key={m} x={labelW + i * (cell + gap)} y={11} fontSize={11} fill={t.muted} className="tnum">
              {m.slice(2, 4)}
            </text>
          ))}
          {panel.districts.map((d, gi) => {
            const y = topH + gi * (cellH + gap);
            const selected = d.name === selectedGu;
            return (
              <g key={d.code}>
                <text x={labelW - 6} y={y + cellH - 2} fontSize={10} textAnchor="end" fill={selected ? t.ink : t.muted} fontWeight={selected ? 700 : 400}>
                  {d.name}
                </text>
                {grid[gi].map((k, mi) => (
                  <rect
                    key={mi}
                    x={labelW + mi * (cell + gap)}
                    y={y}
                    width={cell}
                    height={cellH}
                    rx={1}
                    fill={colorOf.get(k) ?? t.noData}
                    onPointerEnter={() => setHover({ gi, mi })}
                  />
                ))}
                {selected && (
                  <rect x={labelW - 1.5} y={y - 1.5} width={cols * (cell + gap) + 2} height={cellH + 3} fill="none" stroke={t.selection} strokeWidth={1} rx={2} />
                )}
              </g>
            );
          })}
        </svg>
        <p className="mt-2 min-h-5 text-xs text-ink-2" aria-live="polite">
          {hover
            ? `${panel.districts[hover.gi].name} · ${monthLabel(panel.months[hover.mi])} · ${classes.find((c) => c.key === grid[hover.gi][hover.mi])?.label ?? ""}`
            : "칸 위에 포인터를 올리면 구·월과 상태를 표시합니다. 가로축 숫자는 연도(20XX)입니다."}
        </p>
      </div>
    </div>
  );
}
