import { geoMercator, geoPath } from "d3-geo";
import { useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useChartTheme, type ChartTheme } from "@/lib/chartTheme";
import type { SeoulGeo } from "@/lib/data";
import { cn } from "@/lib/utils";

export const LOW_TRADE_THRESHOLD = 5;

export type MapMetric = "price_per_m2" | "jeonse_ratio" | "trade_cnt";
export const MAP_METRICS: Record<MapMetric, { label: string; unit: string }> = {
  price_per_m2: { label: "면적당 가격", unit: "만원/㎡" },
  jeonse_ratio: { label: "전세가율", unit: "%" },
  trade_cnt: { label: "거래 건수", unit: "건" },
};

export type MapStatus = "available" | "missing" | "low_trade" | "no_data";
export const STATUS_LABEL: Record<MapStatus, string> = {
  available: "표시 가능",
  missing: "값 결측",
  low_trade: "저거래(5건 미만)",
  no_data: "해당 월 자료 없음",
};

export interface MapDatum {
  gu_code: string;
  gu: string;
  value: number | null;
  trade: number | null;
  status: MapStatus;
  /** categorical override (cluster maps) */
  category?: { name: string; color: string };
}

/** Same semantics as map_view.build_map_features. */
export function mapStatus(present: boolean, trade: number | null, value: number | null): MapStatus {
  if (!present) return "no_data";
  if (trade !== null && trade < LOW_TRADE_THRESHOLD) return "low_trade";
  if (value === null) return "missing";
  return "available";
}

const W = 640;
const H = 520;
const BINS = 7;

function fillFor(d: MapDatum, t: ChartTheme, lo: number, hi: number) {
  if (d.category) return d.category.color;
  if (d.status === "no_data") return t.noData;
  if (d.status === "missing") return "url(#hatch-missing)";
  if (d.status === "low_trade") return "url(#hatch-low)";
  const p = hi === lo ? 0.5 : ((d.value as number) - lo) / (hi - lo);
  return t.ramp[Math.min(BINS - 1, Math.max(0, Math.floor(p * BINS)))];
}

export function SeoulMap({
  geo,
  data,
  selectedGu,
  onSelect,
  unit,
  ariaLabel,
  showLabels = true,
  compact = false,
}: {
  geo: SeoulGeo;
  data: MapDatum[];
  selectedGu?: string;
  onSelect?: (gu: string) => void;
  unit: string;
  ariaLabel: string;
  showLabels?: boolean;
  compact?: boolean;
}) {
  const t = useChartTheme();
  const wrap = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<{ gu: string; x: number; y: number } | null>(null);
  const byCode = useMemo(() => new Map(data.map((d) => [d.gu_code, d])), [data]);
  const { paths } = useMemo(() => {
    const projection = geoMercator().fitExtent(
      [
        [8, 8],
        [W - 8, H - 8],
      ],
      geo,
    );
    const path = geoPath(projection);
    return {
      paths: geo.features.map((f) => ({
        code: f.properties.gu_code,
        gu: f.properties.gu,
        d: path(f) ?? "",
        c: path.centroid(f),
      })),
    };
  }, [geo]);
  const usable = data.filter((d) => d.status === "available" && d.value !== null).map((d) => d.value as number);
  const lo = usable.length ? Math.min(...usable) : 0;
  const hi = usable.length ? Math.max(...usable) : 1;
  const ordered = [...paths].sort((a, b) => Number(a.gu === selectedGu) - Number(b.gu === selectedGu));
  const hovered = hover ? byCode.get(paths.find((p) => p.gu === hover.gu)?.code ?? "") : undefined;

  const showTip = (gu: string, clientX: number, clientY: number) => {
    const box = wrap.current?.getBoundingClientRect();
    if (!box) return;
    setHover({ gu, x: clientX - box.left, y: clientY - box.top });
  };

  const onKey = (event: KeyboardEvent<SVGPathElement>, gu: string) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onSelect?.(gu);
    }
  };

  return (
    <div ref={wrap} className="relative w-full" onPointerLeave={() => setHover(null)}>
      <svg viewBox={`0 0 ${W} ${H}`} className={cn("block h-auto w-full", compact ? "max-h-[360px]" : "max-h-[560px]")} role="group" aria-label={ariaLabel}>
        <defs>
          <pattern id="hatch-missing" patternUnits="userSpaceOnUse" width="7" height="7" patternTransform="rotate(45)">
            <rect width="7" height="7" fill={t.noData} />
            <line x1="0" y1="0" x2="0" y2="7" stroke={t.missing} strokeWidth="3" />
          </pattern>
          <pattern id="hatch-low" patternUnits="userSpaceOnUse" width="7" height="7" patternTransform="rotate(135)">
            <rect width="7" height="7" fill={t.missing} />
            <line x1="0" y1="0" x2="0" y2="7" stroke={t.lowTrade} strokeWidth="3.5" />
          </pattern>
        </defs>
        {ordered.map((p) => {
          const d = byCode.get(p.code);
          const selected = p.gu === selectedGu;
          const datum: MapDatum = d ?? { gu_code: p.code, gu: p.gu, value: null, trade: null, status: "no_data" };
          const label = `${p.gu}: ${datum.category ? datum.category.name : datum.value === null ? STATUS_LABEL[datum.status] : `${datum.value.toLocaleString("ko-KR", { maximumFractionDigits: 1 })} ${unit}`}${datum.trade !== null ? `, 거래 ${datum.trade}건` : ""}${selected ? ", 선택됨" : ""}`;
          return (
            <path
              key={p.code}
              d={p.d}
              fill={fillFor(datum, t, lo, hi)}
              stroke={selected ? t.selection : t.surface}
              strokeWidth={selected ? 3.5 : 1.25}
              strokeLinejoin="round"
              className={cn(onSelect && "cursor-pointer outline-none", "transition-[filter] hover:brightness-110 focus-visible:brightness-110")}
              role={onSelect ? "button" : "img"}
              tabIndex={onSelect ? 0 : -1}
              aria-label={label}
              aria-pressed={onSelect ? selected : undefined}
              data-gu={p.gu}
              onClick={() => onSelect?.(p.gu)}
              onKeyDown={(e) => onKey(e, p.gu)}
              onPointerMove={(e) => showTip(p.gu, e.clientX, e.clientY)}
              onFocus={(e) => {
                const r = (e.target as SVGPathElement).getBoundingClientRect();
                showTip(p.gu, r.left + r.width / 2, r.top + r.height / 2);
              }}
              onBlur={() => setHover(null)}
            />
          );
        })}
        {showLabels &&
          paths.map((p) => {
            const selected = p.gu === selectedGu;
            return (
              <text
                key={`l-${p.code}`}
                x={p.c[0]}
                y={p.c[1]}
                textAnchor="middle"
                dominantBaseline="central"
                pointerEvents="none"
                fontSize={selected ? 15 : 11.5}
                fontWeight={selected ? 700 : 500}
                fill={t.ink}
                stroke={t.surface}
                strokeWidth={selected ? 4 : 3}
                paintOrder="stroke"
                className={cn(!selected && "max-sm:hidden")}
              >
                {p.gu.replace(/구$/, "")}
              </text>
            );
          })}
      </svg>
      {hover && hovered && (
        <div
          className="pointer-events-none absolute z-10 min-w-36 -translate-x-1/2 rounded-lg border px-3 py-2 text-xs shadow-[var(--shadow-pop)]"
          style={{
            left: Math.min(Math.max(hover.x, 80), (wrap.current?.clientWidth ?? 300) - 80),
            top: hover.y + 18,
            background: t.surface,
            borderColor: t.axis,
            color: t.ink,
          }}
        >
          <p className="font-semibold">{hovered.gu}</p>
          {hovered.category ? (
            <p className="text-ink-2">{hovered.category.name}</p>
          ) : (
            <p className="tnum">
              <span className="font-semibold">
                {hovered.value === null ? "자료 없음" : hovered.value.toLocaleString("ko-KR", { maximumFractionDigits: 1 })}
              </span>{" "}
              <span className="text-ink-2">{hovered.value === null ? "" : unit}</span>
            </p>
          )}
          {hovered.trade !== null && <p className="tnum text-ink-2">거래 {hovered.trade}건</p>}
          {!hovered.category && <p className="text-muted">{STATUS_LABEL[hovered.status]}</p>}
        </div>
      )}
    </div>
  );
}

export function MapLegend({ data, unit, categorical }: { data: MapDatum[]; unit: string; categorical?: { name: string; color: string }[] }) {
  const t = useChartTheme();
  if (categorical) {
    return (
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-2">
        {categorical.map((c) => (
          <li key={c.name} className="flex items-center gap-1.5">
            <span className="inline-block size-3 rounded-[3px]" style={{ background: c.color }} aria-hidden />
            {c.name}
          </li>
        ))}
        <li className="flex items-center gap-1.5">
          <span className="inline-block size-3 rounded-[3px] border-2" style={{ borderColor: t.selection }} aria-hidden />
          선택 구 테두리
        </li>
      </ul>
    );
  }
  const usable = data.filter((d) => d.status === "available" && d.value !== null).map((d) => d.value as number);
  const lo = usable.length ? Math.min(...usable) : 0;
  const hi = usable.length ? Math.max(...usable) : 0;
  const fmt = (v: number) => v.toLocaleString("ko-KR", { maximumFractionDigits: unit === "%" ? 1 : 0 });
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-ink-2">
      <div className="flex items-center gap-2">
        <span className="tnum">{fmt(lo)}</span>
        <span className="flex overflow-hidden rounded-[3px]" aria-hidden>
          {t.ramp.map((c) => (
            <span key={c} className="inline-block h-3 w-5" style={{ background: c }} />
          ))}
        </span>
        <span className="tnum">
          {fmt(hi)} {unit}
        </span>
      </div>
      <Swatch pattern="missing" label="값 결측" />
      <Swatch pattern="low" label="저거래(5건 미만)" />
      <Swatch color={t.noData} label="자료 없음" />
      <span className="flex items-center gap-1.5">
        <span className="inline-block size-3 rounded-[3px] border-2" style={{ borderColor: t.selection }} aria-hidden />
        선택 구 테두리
      </span>
    </div>
  );
}

function Swatch({ color, pattern, label }: { color?: string; pattern?: "missing" | "low"; label: string }) {
  return (
    <span className="flex items-center gap-1.5">
      <svg width="14" height="14" aria-hidden className="rounded-[3px]">
        <rect width="14" height="14" fill={pattern ? `url(#hatch-${pattern})` : color} />
      </svg>
      {label}
    </span>
  );
}
