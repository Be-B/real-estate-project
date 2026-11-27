import type { ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  LabelList,
  Line,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
  Area,
} from "recharts";
import { useChartTheme, type ChartTheme } from "@/lib/chartTheme";
import { monthLabel } from "@/lib/format";

/* ---------- shared tooltip: value strong, series name secondary, line keys ---------- */
interface TipRow {
  name: string;
  value: number | null;
  color: string;
  dash?: boolean;
}

function TooltipCard({ title, rows, t }: { title: ReactNode; rows: TipRow[]; t: ChartTheme }) {
  return (
    <div
      className="min-w-40 rounded-lg border px-3 py-2 text-xs shadow-[var(--shadow-pop)]"
      style={{ background: t.surface, borderColor: t.axis, color: t.ink }}
    >
      <p className="mb-1 font-medium" style={{ color: t.ink2 }}>
        {title}
      </p>
      <ul className="space-y-0.5">
        {rows.map((r) => (
          <li key={r.name} className="flex items-center gap-2">
            <svg width="12" height="4" aria-hidden>
              <line x1="1" x2="11" y1="2" y2="2" stroke={r.color} strokeWidth="2.5" strokeLinecap="round" strokeDasharray={r.dash ? "3 2" : undefined} />
            </svg>
            <span className="tnum font-semibold">{r.value === null || r.value === undefined ? "자료 없음" : r.value.toLocaleString("ko-KR", { maximumFractionDigits: 2 })}</span>
            <span style={{ color: t.ink2 }}>{r.name}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function axisProps(t: ChartTheme) {
  return {
    stroke: t.axis,
    tick: { fill: t.muted, fontSize: 12 },
    tickLine: false,
  } as const;
}

/* ---------- time series (lines, bars or areas on ONE y axis) ---------- */
export interface Series {
  key: string;
  label: string;
  color?: string;
  kind?: "line" | "bar" | "area" | "stackedArea";
  dash?: boolean;
}

export function TimeSeriesChart({
  data,
  series,
  height = 260,
  xKey = "month",
  yUnit,
  yDomain,
  yTickFormatter,
  yTicks,
  refY,
  refArea,
  ariaLabel,
  xFormatter = monthLabel,
}: {
  data: Record<string, unknown>[];
  series: Series[];
  height?: number;
  xKey?: string;
  yUnit?: string;
  yDomain?: [number | "auto" | "dataMin" | "dataMax", number | "auto" | "dataMin" | "dataMax"];
  yTickFormatter?: (v: number) => string;
  yTicks?: number[];
  refY?: number;
  refArea?: { x1: string; x2: string; label?: string }[];
  ariaLabel: string;
  xFormatter?: (v: string) => string;
}) {
  const t = useChartTheme();
  const colors = series.map((s, i) => s.color ?? t.series[i % t.series.length]);
  return (
    <div role="img" aria-label={ariaLabel} className="w-full">
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={data} margin={{ top: yUnit ? 22 : 8, right: 12, bottom: 0, left: 0 }}>
          <CartesianGrid stroke={t.grid} vertical={false} />
          {refArea?.map((a) => (
            <ReferenceArea key={a.x1} x1={a.x1} x2={a.x2} fill={t.grid} fillOpacity={0.6} ifOverflow="extendDomain" label={a.label ? { value: a.label, fill: t.muted, fontSize: 11, position: "insideTop" } : undefined} />
          ))}
          <XAxis dataKey={xKey} {...axisProps(t)} tickFormatter={xFormatter} minTickGap={28} interval="preserveStartEnd" />
          <YAxis
            {...axisProps(t)}
            axisLine={false}
            width={56}
            domain={yDomain ?? ["auto", "auto"]}
            ticks={yTicks}
            tickFormatter={yTickFormatter ?? ((v: number) => v.toLocaleString("ko-KR"))}
            label={yUnit ? { value: yUnit, angle: 0, position: "insideTopLeft", fill: t.muted, fontSize: 11, dy: -20, dx: 6 } : undefined}
          />
          {refY !== undefined && <ReferenceLine y={refY} stroke={t.axis} strokeWidth={1} />}
          <Tooltip
            cursor={{ stroke: t.axis, strokeWidth: 1 }}
            content={({ active, label, payload }) =>
              active && payload?.length ? (
                <TooltipCard
                  t={t}
                  title={xFormatter(String(label))}
                  rows={series.map((s, i) => ({
                    name: s.label,
                    value: (payload.find((p) => p.dataKey === s.key)?.value as number | null) ?? null,
                    color: colors[i],
                    dash: s.dash,
                  }))}
                />
              ) : null
            }
          />
          {series.map((s, i) => {
            const color = colors[i];
            if (s.kind === "bar")
              return <Bar key={s.key} dataKey={s.key} name={s.label} fill={color} maxBarSize={24} radius={[3, 3, 0, 0]} isAnimationActive={false} />;
            if (s.kind === "area" || s.kind === "stackedArea")
              return (
                <Area
                  key={s.key}
                  dataKey={s.key}
                  name={s.label}
                  type="monotone"
                  stackId={s.kind === "stackedArea" ? "stack" : undefined}
                  stroke={color}
                  strokeWidth={s.kind === "stackedArea" ? 1.5 : 2}
                  fill={color}
                  fillOpacity={s.kind === "stackedArea" ? 0.55 : 0.1}
                  isAnimationActive={false}
                />
              );
            return (
              <Line
                key={s.key}
                dataKey={s.key}
                name={s.label}
                type="linear"
                stroke={color}
                strokeWidth={2}
                strokeDasharray={s.dash ? "6 4" : undefined}
                dot={false}
                activeDot={{ r: 4, stroke: t.surface, strokeWidth: 2 }}
                connectNulls={false}
                isAnimationActive={false}
              />
            );
          })}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

/* ---------- horizontal bars with value at the tip ---------- */
export function HBarChart({
  data,
  categoryKey,
  valueKey,
  color,
  colorFor,
  valueFormatter = (v) => v.toFixed(2),
  refX,
  ariaLabel,
  categoryWidth = 132,
  height,
  domain,
}: {
  data: Record<string, unknown>[];
  categoryKey: string;
  valueKey: string;
  color?: string;
  colorFor?: (row: Record<string, unknown>) => string;
  valueFormatter?: (v: number) => string;
  refX?: number;
  ariaLabel: string;
  categoryWidth?: number;
  height?: number;
  domain?: [number | "auto" | "dataMin", number | "auto" | "dataMax"];
}) {
  const t = useChartTheme();
  const h = height ?? Math.max(120, data.length * 34 + 36);
  return (
    <div role="img" aria-label={ariaLabel} className="w-full">
      <ResponsiveContainer width="100%" height={h}>
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 56, bottom: 4, left: 0 }} barCategoryGap={8}>
          <CartesianGrid stroke={t.grid} horizontal={false} />
          <XAxis type="number" {...axisProps(t)} domain={domain ?? ["auto", "auto"]} tickFormatter={(v: number) => v.toLocaleString("ko-KR")} />
          <YAxis
            type="category"
            dataKey={categoryKey}
            {...axisProps(t)}
            axisLine={false}
            width={categoryWidth}
            tick={{ fill: t.ink2, fontSize: 12 }}
            interval={0}
          />
          {refX !== undefined && <ReferenceLine x={refX} stroke={t.ink2} strokeWidth={1} />}
          <Tooltip
            cursor={{ fill: t.grid, fillOpacity: 0.5 }}
            content={({ active, payload }) =>
              active && payload?.length ? (
                <TooltipCard
                  t={t}
                  title={String(payload[0].payload[categoryKey])}
                  rows={[{ name: valueKey, value: payload[0].value as number, color: color ?? t.series[0] }]}
                />
              ) : null
            }
          />
          <Bar dataKey={valueKey} maxBarSize={22} radius={4} isAnimationActive={false} fill={color ?? t.series[0]}>
            {colorFor && data.map((row, i) => <Cell key={i} fill={colorFor(row)} />)}
            <LabelList
              dataKey={valueKey}
              position="right"
              formatter={(v: unknown) => (typeof v === "number" ? valueFormatter(v) : "")}
              style={{ fill: t.ink2, fontSize: 12, fontVariantNumeric: "tabular-nums" }}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/* ---------- column bars on a category axis (histograms, counts) ---------- */
export function ColumnChart({
  data,
  xKey,
  valueKey,
  label,
  height = 240,
  color,
  ariaLabel,
  xFormatter,
  refX,
  gap = 2,
}: {
  data: Record<string, unknown>[];
  xKey: string;
  valueKey: string;
  label: string;
  height?: number;
  color?: string;
  ariaLabel: string;
  xFormatter?: (v: string) => string;
  refX?: string;
  gap?: number;
}) {
  const t = useChartTheme();
  return (
    <div role="img" aria-label={ariaLabel} className="w-full">
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barCategoryGap={gap}>
          <CartesianGrid stroke={t.grid} vertical={false} />
          <XAxis dataKey={xKey} {...axisProps(t)} tickFormatter={xFormatter} minTickGap={16} interval="preserveStartEnd" />
          <YAxis {...axisProps(t)} axisLine={false} width={48} tickFormatter={(v: number) => v.toLocaleString("ko-KR")} />
          {refX !== undefined && <ReferenceLine x={refX} stroke={t.ink2} />}
          <Tooltip
            cursor={{ fill: t.grid, fillOpacity: 0.6 }}
            content={({ active, payload, label: l }) =>
              active && payload?.length ? (
                <TooltipCard t={t} title={xFormatter ? xFormatter(String(l)) : String(l)} rows={[{ name: label, value: payload[0].value as number, color: color ?? t.series[0] }]} />
              ) : null
            }
          />
          <Bar dataKey={valueKey} fill={color ?? t.series[0]} radius={[3, 3, 0, 0]} maxBarSize={28} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/* ---------- scatter (Q-Q, PCA, strips) ---------- */
export interface ScatterGroup {
  name: string;
  color: string;
  points: { x: number; y: number; label?: string; emphasis?: boolean }[];
}

export function ScatterPlot({
  groups,
  xLabel,
  yLabel,
  height = 300,
  ariaLabel,
  diagonal,
  xDomain,
  yDomain,
  xTicks,
  xTickFormatter,
  refY,
}: {
  groups: ScatterGroup[];
  xLabel: string;
  yLabel: string;
  height?: number;
  ariaLabel: string;
  diagonal?: boolean;
  xDomain?: [number, number];
  yDomain?: [number | "auto", number | "auto"];
  xTicks?: number[];
  xTickFormatter?: (v: number) => string;
  refY?: number;
}) {
  const t = useChartTheme();
  return (
    <div role="img" aria-label={ariaLabel} className="w-full">
      <ResponsiveContainer width="100%" height={height}>
        <ScatterChart margin={{ top: 12, right: 16, bottom: 18, left: 0 }}>
          <CartesianGrid stroke={t.grid} />
          <XAxis
            type="number"
            dataKey="x"
            name={xLabel}
            {...axisProps(t)}
            domain={xDomain ?? ["auto", "auto"]}
            ticks={xTicks}
            tickFormatter={xTickFormatter ?? ((v: number) => (Math.abs(v) >= 10 ? v.toFixed(0) : v.toFixed(1)))}
            label={{ value: xLabel, position: "insideBottom", dy: 16, fill: t.muted, fontSize: 11 }}
          />
          <YAxis
            type="number"
            dataKey="y"
            name={yLabel}
            {...axisProps(t)}
            axisLine={false}
            width={52}
            domain={yDomain ?? ["auto", "auto"]}
            tickFormatter={(v: number) => (Math.abs(v) >= 10 ? v.toFixed(0) : v.toFixed(1))}
            label={{ value: yLabel, angle: -90, position: "insideLeft", fill: t.muted, fontSize: 11, dx: 12 }}
          />
          <ZAxis range={[44, 44]} />
          {refY !== undefined && <ReferenceLine y={refY} stroke={t.axis} />}
          {diagonal && (
            <ReferenceLine
              segment={diagonalSegment(groups)}
              stroke={t.muted}
              strokeDasharray="4 4"
              ifOverflow="extendDomain"
            />
          )}
          <Tooltip
            cursor={false}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const p = payload[0].payload as { x: number; y: number; label?: string; group?: string };
              return (
                <TooltipCard
                  t={t}
                  title={p.label ?? p.group ?? ""}
                  rows={[
                    { name: xLabel, value: Number(p.x.toFixed(3)), color: t.axis },
                    { name: yLabel, value: Number(p.y.toFixed(3)), color: t.axis },
                  ]}
                />
              );
            }}
          />
          {groups.map((g) => (
            <Scatter
              key={g.name}
              name={g.name}
              data={g.points.map((p) => ({ ...p, group: g.name }))}
              fill={g.color}
              stroke={t.surface}
              strokeWidth={1.5}
              isAnimationActive={false}
              shape={(props: unknown) => {
                const { cx, cy, payload } = props as { cx: number; cy: number; payload: { emphasis?: boolean; label?: string } };
                const r = payload.emphasis ? 7 : 4.5;
                return (
                  <g>
                    <circle cx={cx} cy={cy} r={r} fill={g.color} stroke={payload.emphasis ? t.ink : t.surface} strokeWidth={payload.emphasis ? 2 : 1.5} />
                    {payload.emphasis && payload.label && (
                      <text x={cx} y={cy - 12} textAnchor="middle" fontSize={12} fontWeight={600} fill={t.ink}>
                        {payload.label}
                      </text>
                    )}
                  </g>
                );
              }}
            />
          ))}
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}

function diagonalSegment(groups: ScatterGroup[]): [{ x: number; y: number }, { x: number; y: number }] {
  const xs = groups.flatMap((g) => g.points.map((p) => p.x));
  const lo = Math.min(...xs);
  const hi = Math.max(...xs);
  return [
    { x: lo, y: lo },
    { x: hi, y: hi },
  ];
}
