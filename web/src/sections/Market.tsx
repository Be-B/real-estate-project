import { useMemo } from "react";
import { TimeSeriesChart } from "@/components/charts";
import { ChartBlock, DataTable, DownloadCsv, Stat } from "@/components/common";
import { useWorkbench } from "@/lib/context";
import { useChartTheme } from "@/lib/chartTheme";
import { districtRows, type MonthRow } from "@/lib/data";
import { fmt, monthLabel } from "@/lib/format";
import { useFilters } from "@/lib/state";

export function useSelectedRows(): MonthRow[] {
  const { panel } = useWorkbench();
  const { gu, start, end } = useFilters();
  return useMemo(() => districtRows(panel, gu, start, end), [panel, gu, start, end]);
}

export function SelectedDownload({ label = "선택 데이터 CSV 내려받기" }: { label?: string }) {
  const { bundle } = useWorkbench();
  const { gu } = useFilters();
  const rows = useSelectedRows();
  return <DownloadCsv rows={rows.map((r) => ({ gu, ...r }))} filename={`${gu}_${bundle.run.run_id}.csv`} label={label} />;
}

export function SelectedSummary() {
  const { gu, start, end } = useFilters();
  const rows = useSelectedRows();
  const priced = rows.filter((r) => typeof r.price_per_m2 === "number");
  const latestPrice = priced.at(-1);
  const latest = rows.at(-1);
  return (
    <div className="grid gap-3 sm:grid-cols-3">
      <Stat label="선택 기간" value={`${monthLabel(start)} – ${monthLabel(end)}`} note={`${gu} · ${rows.length}개월`} />
      <Stat
        label={latestPrice ? `최근 관측 가격 · ${monthLabel(latestPrice.month)}` : "최근 관측 가격"}
        value={latestPrice ? `${fmt.int(latestPrice.price_per_m2 as number)} 만원/㎡` : "자료 없음"}
      />
      <Stat
        label="최근 전세가율"
        value={typeof latest?.jeonse_ratio === "number" ? fmt.share1(latest.jeonse_ratio) : "자료 없음"}
        note={latest ? monthLabel(latest.month) : undefined}
      />
    </div>
  );
}

/** Price per m² line (single series, no legend box: the title names it). */
export function PriceChart({ height = 260 }: { height?: number }) {
  const { gu } = useFilters();
  const rows = useSelectedRows();
  return (
    <ChartBlock
      title={`${gu}의 월별 면적당 매매가격`}
      description="계약월 60㎡ 이상 85㎡ 미만 매매의 구 중위 면적당 가격(만원/㎡). 매매 5건 미만 월은 비워 둡니다."
      table={<DataTable caption="가격" rows={rows.map((r) => ({ 월: r.month, "가격(만원/㎡)": r.price_per_m2, "결측 표시": r.missing_price }))} columns={[{ key: "월", label: "월" }, { key: "가격(만원/㎡)", label: "가격(만원/㎡)", align: "right" }, { key: "결측 표시", label: "결측 표시" }]} maxHeight={320} />}
    >
      <TimeSeriesChart data={rows} series={[{ key: "price_per_m2", label: "면적당 가격(만원/㎡)" }]} height={height} yUnit="만원/㎡" ariaLabel={`${gu} 월별 면적당 가격 추이`} />
    </ChartBlock>
  );
}

/** Price and jeonse ratio as two aligned charts — never one dual-axis chart. */
export function PriceAndJeonse() {
  const { gu } = useFilters();
  const rows = useSelectedRows();
  const t = useChartTheme();
  const data: MonthRow[] = rows.map((r) => ({ ...r, jeonse_pct: typeof r.jeonse_ratio === "number" ? r.jeonse_ratio * 100 : null }));
  return (
    <ChartBlock
      title={`${gu}: 가격과 전세가율은 함께 움직였나?`}
      description="두 지표는 단위가 달라 같은 시간축의 두 차트로 나눠 그렸습니다."
      table={
        <DataTable
          caption="가격·전세가율"
          rows={data.map((r) => ({ 월: r.month, "가격(만원/㎡)": r.price_per_m2, "전세가율(%)": r.jeonse_pct }))}
          columns={[{ key: "월", label: "월" }, { key: "가격(만원/㎡)", label: "가격(만원/㎡)", align: "right" }, { key: "전세가율(%)", label: "전세가율(%)", align: "right" }]}
          maxHeight={320}
        />
      }
    >
      <p className="mb-1 text-xs font-medium text-ink-2">면적당 가격 · 만원/㎡</p>
      <TimeSeriesChart data={data} series={[{ key: "price_per_m2", label: "면적당 가격(만원/㎡)", color: t.series[0] }]} height={200} ariaLabel={`${gu} 면적당 가격`} />
      <p className="mb-1 mt-4 text-xs font-medium text-ink-2">전세가율 · %</p>
      <TimeSeriesChart data={data} series={[{ key: "jeonse_pct", label: "전세가율(%)", color: t.series[1] }]} height={170} ariaLabel={`${gu} 전세가율`} />
    </ChartBlock>
  );
}

export function RatesAndVolume() {
  const { gu } = useFilters();
  const rows = useSelectedRows();
  const t = useChartTheme();
  return (
    <div className="space-y-6">
      <ChartBlock
        title={`${gu} 선택 기간의 기준금리`}
        description="한국은행 ECOS 월별 기준금리(%). 서울 전체에 같은 값입니다."
        table={<DataTable caption="금리·거래량" rows={rows.map((r) => ({ 월: r.month, "기준금리(%)": r.base_rate, "거래 건수": r.trade_cnt }))} columns={[{ key: "월", label: "월" }, { key: "기준금리(%)", label: "기준금리(%)", align: "right" }, { key: "거래 건수", label: "거래 건수", align: "right" }]} maxHeight={320} />}
      >
        <TimeSeriesChart data={rows} series={[{ key: "base_rate", label: "기준금리(%)", color: t.ink2 }]} height={190} yUnit="%" ariaLabel={`${gu} 기준금리`} />
      </ChartBlock>
      <ChartBlock title="월별 매매 거래 건수" description="수집된 빈 월은 0건, 미수집 월은 결측입니다.">
        <TimeSeriesChart data={rows} series={[{ key: "trade_cnt", label: "거래 건수(건)", kind: "bar" }]} height={200} yUnit="건" ariaLabel={`${gu} 월별 거래 건수`} />
      </ChartBlock>
    </div>
  );
}

export function QualityTable() {
  const rows = useSelectedRows();
  const missing = rows.filter((r) => r.missing_price === true).length;
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="가격 결측 표시 월" value={`${missing} / ${rows.length}`} />
        <Stat label="매매 조회 완료 월" value={`${rows.filter((r) => r.sale_collected === true).length} / ${rows.length}`} />
        <Stat label="전월세 조회 완료 월" value={`${rows.filter((r) => r.rent_collected === true).length} / ${rows.length}`} />
      </div>
      <DataTable
        caption="품질"
        rows={rows.map((r) => ({
          월: r.month,
          "가격(만원/㎡)": r.price_per_m2,
          "매매 건수": r.trade_cnt,
          "전세 건수": r.jeonse_cnt,
          "가격 결측": r.missing_price,
          "매매 조회": r.sale_collected,
          "전월세 조회": r.rent_collected,
        }))}
        columns={[
          { key: "월", label: "월" },
          { key: "가격(만원/㎡)", label: "가격(만원/㎡)", align: "right" },
          { key: "매매 건수", label: "매매 건수", align: "right" },
          { key: "전세 건수", label: "전세 건수", align: "right" },
          { key: "가격 결측", label: "가격 결측" },
          { key: "매매 조회", label: "매매 조회" },
          { key: "전월세 조회", label: "전월세 조회" },
        ]}
        maxHeight={360}
      />
      <p className="text-xs text-muted">수집된 빈 월은 거래 0건, 미수집 월은 결측으로 표시합니다. 과거 신고 이력은 별도 자료 없이는 복원하지 않습니다.</p>
    </div>
  );
}
