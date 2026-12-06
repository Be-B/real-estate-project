import { geoMercator, geoPath } from "d3-geo";
import { useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useChartTheme, type ChartTheme } from "@/lib/chartTheme";
import type { DistrictEffectDistrict, SeoulGeo } from "@/lib/data";
import { fmt } from "@/lib/format";
import { cn } from "@/lib/utils";

const W = 560;
const H = 460;

const hex = (c: string) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
function mix(a: string, b: string, p: number) {
  const x = hex(a);
  const y = hex(b);
  return `rgb(${x.map((v, i) => Math.round(v + (y[i] - v) * p)).join(",")})`;
}

/** Diverging fill: negative (news helps) to the teal pole, positive (news hurts) to the ochre pole, 0 = paper. */
export function divergingFill(t: ChartTheme, value: number, limit: number) {
  const p = limit > 0 ? Math.min(1, Math.abs(value) / limit) : 0;
  return mix(t.diverge.mid, value < 0 ? t.diverge.neg : t.diverge.pos, 0.12 + 0.88 * p);
}

export const withheld = (d: DistrictEffectDistrict) => d.ci_95 === null || d.complete_months === false;

export function excludesZero(d: DistrictEffectDistrict) {
  if (!d.ci_95 || d.complete_months === false) return null;
  if (d.ci_95[1] < 0) return "helps" as const;
  if (d.ci_95[0] > 0) return "hurts" as const;
  return null;
}

/**
 * Seoul 25-district choropleth of a signed difference. Negative = news-aware model made smaller errors.
 * Districts whose 95% interval excludes zero get a heavy ink outline (never colour alone: the same fact is
 * in the tooltip and in the table below the map).
 */
export function DistrictEffectMap({
  geo,
  districts,
  limit,
  ariaLabel,
}: {
  geo: SeoulGeo;
  districts: DistrictEffectDistrict[];
  limit: number;
  ariaLabel: string;
}) {
  const t = useChartTheme();
  const wrap = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<{ code: string; x: number; y: number } | null>(null);
  const byCode = useMemo(() => new Map(districts.map((d) => [d.gu_code, d])), [districts]);
  const paths = useMemo(() => {
    const projection = geoMercator().fitExtent(
      [
        [8, 8],
        [W - 8, H - 8],
      ],
      geo,
    );
    const path = geoPath(projection);
    return geo.features.map((f) => ({ code: f.properties.gu_code, gu: f.properties.gu, d: path(f) ?? "", c: path.centroid(f) }));
  }, [geo]);
  const hovered = hover ? byCode.get(hover.code) : undefined;
  // draw flagged districts last so their heavy outline is not covered by neighbours
  const ordered = [...paths].sort((a, b) => Number(!!byCode.get(a.code) && excludesZero(byCode.get(a.code)!) !== null) - Number(!!byCode.get(b.code) && excludesZero(byCode.get(b.code)!) !== null));

  const showTip = (code: string, clientX: number, clientY: number) => {
    const box = wrap.current?.getBoundingClientRect();
    if (box) setHover({ code, x: clientX - box.left, y: clientY - box.top });
  };
  const describe = (gu: string, d?: DistrictEffectDistrict) => {
    if (!d) return `${gu}: 자료 없음`;
    const z = excludesZero(d);
    return `${gu}: 차이 ${fmt.pp2(d.diff)}, 95% 구간 ${withheld(d) ? "구간 보류(결측 달 있음)" : fmt.ci(d.ci_95)}${z === "helps" ? ", 구간이 0보다 작음(뉴스가 도움)" : z === "hurts" ? ", 구간이 0보다 큼(뉴스가 해로움)" : ""}`;
  };
  const onKey = (event: KeyboardEvent<SVGPathElement>, code: string) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      const r = (event.target as SVGPathElement).getBoundingClientRect();
      showTip(code, r.left + r.width / 2, r.top + r.height / 2);
    }
  };

  return (
    <div ref={wrap} className="relative w-full" onPointerLeave={() => setHover(null)}>
      <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full max-h-[540px]" role="group" aria-label={ariaLabel}>
        <defs>
          <pattern id="hatch-withheld" patternUnits="userSpaceOnUse" width="7" height="7" patternTransform="rotate(45)">
            <line x1="0" y1="0" x2="0" y2="7" stroke={t.ink} strokeOpacity="0.45" strokeWidth="1.6" />
          </pattern>
        </defs>
        {ordered.map((p) => {
          const d = byCode.get(p.code);
          const z = d ? excludesZero(d) : null;
          return (
            <path
              key={p.code}
              d={p.d}
              fill={d ? divergingFill(t, d.diff, limit) : t.noData}
              stroke={z ? t.selection : t.surface}
              strokeWidth={z ? 3 : 1.25}
              strokeLinejoin="round"
              className="cursor-pointer outline-none transition-[filter] hover:brightness-110 focus-visible:brightness-110"
              role="img"
              tabIndex={0}
              aria-label={describe(p.gu, d)}
              data-gu={p.gu}
              onPointerMove={(e) => showTip(p.code, e.clientX, e.clientY)}
              onFocus={(e) => {
                const r = (e.target as SVGPathElement).getBoundingClientRect();
                showTip(p.code, r.left + r.width / 2, r.top + r.height / 2);
              }}
              onBlur={() => setHover(null)}
              onKeyDown={(e) => onKey(e, p.code)}
            />
          );
        })}
        {paths.map((p) => {
          const d = byCode.get(p.code);
          return d && withheld(d) ? <path key={`h-${p.code}`} d={p.d} fill="url(#hatch-withheld)" stroke="none" pointerEvents="none" /> : null;
        })}
        {paths.map((p) => {
          const d = byCode.get(p.code);
          const z = d ? excludesZero(d) : null;
          return (
            <text
              key={`l-${p.code}`}
              x={p.c[0]}
              y={p.c[1]}
              textAnchor="middle"
              dominantBaseline="central"
              pointerEvents="none"
              fontSize={11.5}
              fontWeight={z ? 700 : 500}
              fill={t.ink}
              stroke={t.surface}
              strokeWidth={3}
              paintOrder="stroke"
              className="max-sm:hidden"
            >
              {p.gu.replace(/구$/, "")}
            </text>
          );
        })}
      </svg>
      {hover && hovered && (
        <div
          className="pointer-events-none absolute z-10 min-w-44 -translate-x-1/2 rounded-lg border px-3 py-2 text-xs shadow-[var(--shadow-pop)]"
          style={{
            left: Math.min(Math.max(hover.x, 96), (wrap.current?.clientWidth ?? 320) - 96),
            top: hover.y + 18,
            background: t.surface,
            borderColor: t.axis,
            color: t.ink,
          }}
        >
          <p className="font-semibold">{hovered.gu}</p>
          <p className="tnum">
            <span className="font-semibold">{fmt.pp2(hovered.diff)}</span> <span className="text-ink-2">{hovered.diff < 0 ? "뉴스가 도움" : "뉴스가 해로움"}</span>
          </p>
          <p className="tnum text-ink-2">95% 구간 {withheld(hovered) ? "구간 보류 (결측 달 있음)" : fmt.ci(hovered.ci_95)}</p>
          <p className="tnum text-ink-2">
            전반기 {fmt.pp2(hovered.diff_first_half)} · 후반기 {fmt.pp2(hovered.diff_second_half)}
          </p>
          <p className="tnum text-muted">시험 {hovered.months}개월</p>
        </div>
      )}
    </div>
  );
}

export function DistrictEffectLegend({ limit, className }: { limit: number; className?: string }) {
  const t = useChartTheme();
  const stops = [-1, -0.66, -0.33, 0, 0.33, 0.66, 1].map((p) => divergingFill(t, p * limit, limit));
  return (
    <div className={cn("flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-ink-2", className)}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="tnum">{fmt.pp2(-limit)} 뉴스가 도움</span>
        <span className="flex overflow-hidden rounded-[3px]" aria-hidden>
          {stops.map((c, i) => (
            <span key={i} className="inline-block h-3 w-6" style={{ background: c }} />
          ))}
        </span>
        <span className="tnum">{fmt.pp2(limit)} 뉴스가 해로움</span>
      </div>
      <span className="flex items-center gap-1.5">
        <span className="inline-block size-3 rounded-[3px] border-[3px]" style={{ borderColor: t.selection }} aria-hidden />
        95% 구간이 0을 벗어남
      </span>
      <span className="flex items-center gap-1.5">
        <svg width="14" height="14" aria-hidden className="rounded-[3px] border border-line-strong">
          <defs>
            <pattern id="hatch-withheld-legend" patternUnits="userSpaceOnUse" width="5" height="5" patternTransform="rotate(45)">
              <line x1="0" y1="0" x2="0" y2="5" stroke={t.ink} strokeOpacity="0.55" strokeWidth="1.4" />
            </pattern>
          </defs>
          <rect width="14" height="14" fill="url(#hatch-withheld-legend)" />
        </svg>
        구간 보류 (결측 달 있음, 색은 점추정)
      </span>
    </div>
  );
}
