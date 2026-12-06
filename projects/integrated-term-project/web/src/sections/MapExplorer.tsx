import { useMemo } from "react";
import { DataTable } from "@/components/common";
import { MAP_METRICS, MapLegend, mapStatus, SeoulMap, STATUS_LABEL, type MapDatum, type MapMetric } from "@/components/SeoulMap";
import { Disclosure } from "@/components/ui/disclosure";
import { Segmented } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { useWorkbench } from "@/lib/context";
import { monthRows } from "@/lib/data";
import { monthLabel } from "@/lib/format";
import { useFilters, useParams } from "@/lib/state";

export function useMapData(metric: MapMetric, month: string): MapDatum[] {
  const { panel } = useWorkbench();
  return useMemo(
    () =>
      monthRows(panel, month).map((r) => {
        const raw = r[metric];
        const value = raw === null ? null : metric === "jeonse_ratio" ? raw * 100 : raw;
        return {
          gu_code: r.gu_code,
          gu: r.gu,
          value,
          trade: r.trade_cnt,
          status: mapStatus(r.present, r.trade_cnt, value),
        };
      }),
    [panel, metric, month],
  );
}

export function MapAttribution() {
  const { bundle } = useWorkbench();
  const a = bundle.geo_attribution;
  return (
    <p className="text-xs leading-relaxed text-muted">
      경계: KOSTAT {String(a.boundary_year ?? 2013)} / southkorea·seoul-maps ({String(a.license ?? "Apache-2.0")}), 단순화 시각화용 ·{" "}
      {String(a.attribution ?? "")}. 기준 연도에 따라 변하는 법적·측량 경계를 뜻하지 않습니다. 지도에는 실제 관측값만 표시하며 예측·매수 우열을 색으로 나타내지
      않습니다.{" "}
      {a.upstream_repo && (
        <a className="underline underline-offset-2 hover:text-ink" href={String(a.upstream_repo)} target="_blank" rel="noreferrer">
          원본 저장소
        </a>
      )}
    </p>
  );
}

/** Metric switch + month control + clickable map, synced to ?map_metric&map_month&gu. */
export function MapExplorer({ compact = false }: { compact?: boolean }) {
  const { panel, geo } = useWorkbench();
  const { gu, end, setGu } = useFilters();
  const [params, patch] = useParams();
  const rawMetric = params.get("map_metric") as MapMetric | null;
  const metric: MapMetric = rawMetric && rawMetric in MAP_METRICS ? rawMetric : "price_per_m2";
  const rawMonth = params.get("map_month");
  const month = rawMonth && panel.months.includes(rawMonth) ? rawMonth : end;
  const data = useMapData(metric, month);
  const { unit, label } = MAP_METRICS[metric];
  const mi = panel.months.indexOf(month);

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
        <Segmented
          label="지도 지표"
          value={metric}
          onValueChange={(v) => patch({ map_metric: v })}
          options={(Object.keys(MAP_METRICS) as MapMetric[]).map((k) => ({ value: k, label: MAP_METRICS[k].label }))}
        />
        <Select
          id="map-month"
          label="지도 기준 월"
          value={month}
          onValueChange={(v) => patch({ map_month: v })}
          options={[...panel.months].reverse().map((m) => ({ value: m, label: monthLabel(m) }))}
        />
      </div>
      <Slider
        label="지도 기준 월 이동"
        value={mi}
        min={0}
        max={panel.months.length - 1}
        onValueChange={(i) => patch({ map_month: panel.months[i] })}
        valueText={monthLabel(month)}
      />
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_15rem]">
        <SeoulMap
          geo={geo}
          data={data}
          selectedGu={gu}
          onSelect={setGu}
          unit={unit}
          compact={compact}
          ariaLabel={`${monthLabel(month)} 서울 25개 구 ${label} 지도. 구를 누르면 관심 구가 바뀝니다. 아래 표에서 같은 값을 확인할 수 있습니다.`}
        />
        <MapSideList data={data} unit={unit} selected={gu} onSelect={setGu} label={label} />
      </div>
      <MapLegend data={data} unit={unit} />
      <MapAttribution />
      <Disclosure title="지도 데이터 표 보기">
        <DataTable
          caption={`${month} ${label}`}
          rows={[...data]
            .sort((a, b) => a.gu.localeCompare(b.gu, "ko"))
            .map((d) => ({ 구: d.gu, 값: d.value, 단위: unit, "거래 건수": d.trade, 상태: STATUS_LABEL[d.status] }))}
          columns={[
            { key: "구", label: "구" },
            { key: "값", label: "값", align: "right" },
            { key: "단위", label: "단위" },
            { key: "거래 건수", label: "거래 건수", align: "right" },
            { key: "상태", label: "상태" },
          ]}
          highlight={(r) => r["구"] === gu}
          maxHeight={360}
        />
      </Disclosure>
    </div>
  );
}

/** Ranked list beside the map: the reading order the colour alone cannot give. */
function MapSideList({
  data,
  unit,
  selected,
  onSelect,
  label,
}: {
  data: MapDatum[];
  unit: string;
  selected: string;
  onSelect: (gu: string) => void;
  label: string;
}) {
  const ranked = [...data].filter((d) => d.status === "available").sort((a, b) => (b.value ?? 0) - (a.value ?? 0));
  const others = data.filter((d) => d.status !== "available");
  const rank = ranked.findIndex((d) => d.gu === selected);
  const sel = data.find((d) => d.gu === selected);
  return (
    <div className="hidden min-w-0 lg:block">
      <p className="text-xs text-muted">선택 구</p>
      <p className="text-xl font-semibold text-ink">{selected}</p>
      <p className="tnum text-sm text-ink-2">
        {sel?.value === null || sel?.value === undefined ? STATUS_LABEL[sel?.status ?? "no_data"] : `${sel.value.toLocaleString("ko-KR", { maximumFractionDigits: 1 })} ${unit}`}
        {rank >= 0 && <span className="text-muted"> · {label} {rank + 1}위 / {ranked.length}</span>}
      </p>
      <ol className="mt-3 max-h-[380px] space-y-0.5 overflow-auto pr-1 text-sm" aria-label={`${label} 높은 순`}>
        {ranked.map((d, i) => (
          <li key={d.gu}>
            <button
              type="button"
              onClick={() => onSelect(d.gu)}
              className={`flex w-full cursor-pointer items-center justify-between gap-2 rounded-md px-2 py-1 text-left hover:bg-surface-2 ${d.gu === selected ? "bg-accent-soft font-semibold text-ink" : "text-ink-2"}`}
            >
              <span>
                <span className="tnum inline-block w-6 text-muted">{i + 1}</span>
                {d.gu}
              </span>
              <span className="tnum">{d.value?.toLocaleString("ko-KR", { maximumFractionDigits: unit === "%" ? 1 : 0 })}</span>
            </button>
          </li>
        ))}
        {others.map((d) => (
          <li key={d.gu} className="flex justify-between px-2 py-1 text-muted">
            <span className="pl-6">{d.gu}</span>
            <span>{STATUS_LABEL[d.status]}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
