import { geoMercator, geoPath } from "d3-geo";
import { useMemo } from "react";
import { Seal } from "@/components/Seal";
import { useWorkbench } from "@/lib/context";
import { panelQuality } from "@/lib/derived";
import { monthLabel } from "@/lib/format";
import { STEP_VERDICTS } from "@/lib/verdicts";

const W = 520;
const H = 430;

/**
 * Cover plate for step 0: the 25 자치구 drawn like a cadastral sheet, with the
 * study's overall verdict stamped over its corner. Boundaries only; no values,
 * so no district is singled out.
 */
export function SeoulCover() {
  const { geo, panel } = useWorkbench();
  const q = panelQuality(panel);
  const v = STEP_VERDICTS[0];
  const shapes = useMemo(() => {
    const projection = geoMercator().fitExtent(
      [
        [14, 14],
        [W - 14, H - 14],
      ],
      geo,
    );
    const path = geoPath(projection);
    return geo.features.map((f) => ({ gu: f.properties.gu, d: path(f) ?? "", c: path.centroid(f) }));
  }, [geo]);

  return (
    <figure className="relative mx-auto w-full max-w-[34rem]">
      <div className="relative overflow-hidden rounded-2xl border border-line-strong bg-surface">
        {/* survey grid behind the map: the 구 × 월 ledger the whole study is built on */}
        <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full" role="img" aria-label={`서울 ${q.districts}개 자치구 경계 지도`}>
          <defs>
            <pattern id="cover-grid" width="26" height="26" patternUnits="userSpaceOnUse">
              <path d="M26 0H0V26" fill="none" stroke="var(--line)" strokeWidth="1" />
            </pattern>
          </defs>
          <rect width={W} height={H} fill="url(#cover-grid)" />
          <g>
            {shapes.map((s) => (
              <path key={s.gu} d={s.d} fill="var(--accent-soft)" stroke="var(--accent)" strokeWidth={1.25} strokeLinejoin="round" />
            ))}
          </g>
          <g className="max-sm:hidden" aria-hidden>
            {shapes.map((s) => (
              <text key={s.gu} x={s.c[0]} y={s.c[1]} textAnchor="middle" dominantBaseline="central" fontSize={11} fill="var(--ink-2)" style={{ paintOrder: "stroke", stroke: "var(--accent-soft)", strokeWidth: 3 }}>
                {s.gu}
              </text>
            ))}
          </g>
        </svg>
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-t border-line px-4 py-2.5 text-xs text-ink-2">
          <span>
            서울 <span className="tnum font-semibold text-ink">{q.districts}</span>개 자치구
          </span>
          <span className="tnum">
            {monthLabel(q.first)}–{monthLabel(q.last)}, <span className="font-semibold text-ink">{q.months}</span>개월
          </span>
        </div>
      </div>
      <Seal
        lines={v.seal}
        label={`판정: ${v.seal.join(" ")}`}
        press
        className="absolute -top-3 right-1 [--seal-size:5.5rem] sm:-top-6 sm:-right-5 sm:[--seal-size:7.25rem] xl:[--seal-size:8rem]"
      />
      <p className="mt-3 text-sm leading-snug text-ink-2">
        <span className="mr-1.5 text-xs font-semibold text-muted">판정</span>
        {v.note}
      </p>
    </figure>
  );
}
