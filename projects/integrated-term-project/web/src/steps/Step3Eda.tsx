import { useMemo } from "react";
import { ColumnChart, HBarChart, TimeSeriesChart } from "@/components/charts";
import { ChartBlock, DataTable, Legend, Panel, Takeaways } from "@/components/common";
import { ReadingGuide, Term } from "@/components/easy";
import { StepHeader } from "@/components/Shell";
import { useChartTheme } from "@/lib/chartTheme";
import { useWorkbench } from "@/lib/context";
import { FEATURE_LABELS, monthRows } from "@/lib/data";
import { fmt, monthLabel } from "@/lib/format";
import { MapExplorer } from "@/sections/MapExplorer";
import { PriceAndJeonse, SelectedSummary } from "@/sections/Market";
import { SeasonalityPanel } from "@/sections/PlanExtras";

export function Step3Eda() {
  const { bundle, panel } = useWorkbench();
  const t = useChartTheme();
  const eda = bundle.research.diagnostics.target_eda;
  const dist = bundle.experiment.target_distribution;
  const last = panel.months[panel.months.length - 1];
  const latest = useMemo(() => monthRows(panel, last).filter((r) => r.price_per_m2 !== null), [panel, last]);
  const top = [...latest].sort((a, b) => (b.price_per_m2 ?? 0) - (a.price_per_m2 ?? 0))[0];
  const bottom = [...latest].sort((a, b) => (a.price_per_m2 ?? 0) - (b.price_per_m2 ?? 0))[0];
  const strongest = [...eda.spearman_correlations].sort((a, b) => Math.abs(b.rho) - Math.abs(a.rho))[0];

  const hist = eda.histogram.counts.map((count, i) => ({
    bin: `${Math.round(eda.histogram.edges[i])}`,
    range: `${eda.histogram.edges[i].toFixed(1)}~${eda.histogram.edges[i + 1].toFixed(1)}%`,
    count,
  }));
  const spear = [...eda.spearman_correlations]
    .sort((a, b) => b.rho - a.rho)
    .map((r) => ({ ...r, label: FEATURE_LABELS[r.feature] ?? r.feature }));

  return (
    <>
      <StepHeader n={3} />
      <Takeaways
        items={[
          {
            figure: `${fmt.int(top?.price_per_m2)} vs ${fmt.int(bottom?.price_per_m2)}만원/㎡`,
            text: `${monthLabel(last)} 면적당 가격이 가장 높은 ${top?.gu}와 가장 낮은 ${bottom?.gu}의 차이는 약 ${fmt.d1((top?.price_per_m2 ?? 0) / (bottom?.price_per_m2 ?? 1))}배입니다.`,
            source: "구·월 패널 · 면적당 가격",
          },
          {
            figure: `중앙값 ${fmt.pct1(eda.quantiles["0.5"])}`,
            text: `정답이 성숙한 ${fmt.int(eda.rows)}개 구·월의 24개월 변동률. 10–90% 구간은 ${fmt.pct1(eda.quantiles["0.1"])} ~ ${fmt.pct1(eda.quantiles["0.9"])}입니다.`,
            source: "연구 진단 · 목표 변수 분포",
          },
          ...(dist
            ? [
                {
                  figure: `${fmt.pct1(dist.train.mean_return_pct)} → ${fmt.pct1(dist.evaluation.mean_return_pct)}`,
                  text: `학습 표본과 시험 표본의 24개월 변동률 평균. 시험 기간에는 하락 비율이 ${fmt.share1(dist.evaluation.negative_share)}로 학습(${fmt.share1(dist.train.negative_share)})보다 훨씬 높았습니다.`,
                  source: "실험 기록 · 목표 분포",
                },
              ]
            : []),
          {
            figure: `ρ = ${fmt.d2(strongest.rho)}`,
            text: `이후 24개월 변동률과 순위상관이 가장 큰 변수는 ${FEATURE_LABELS[strongest.feature] ?? strongest.feature}였습니다. 의존성을 보정하지 않은 상관입니다.`,
            source: "연구 진단 · 순위상관",
          },
        ]}
      />

      <Panel className="mt-8" title="서울 25개 구 지도" description="지표와 월을 바꾸고 구를 누르면 오른쪽 순위와 아래 시계열이 같은 구로 바뀝니다. 선택은 주소에 저장됩니다.">
        <ReadingGuide
          className="mb-4"
          items={[
            <>색이 진할수록 고른 지표(면적당 가격, <Term id="jeonseRatio" /> 등)의 값이 큽니다. 아래 범례에서 색과 값의 대응을 확인하세요.</>,
            "빗금이나 회색 구는 그 달 거래가 5건 미만이거나 자료가 없어 값을 표시하지 않은 곳입니다. ‘0’이 아닙니다.",
            "오른쪽 목록은 같은 값을 큰 순서로 줄 세운 것입니다. 지도는 실제 관측값만 보여 주며 ‘좋은 구·나쁜 구’ 순위가 아닙니다.",
          ]}
        />
        <MapExplorer />
      </Panel>

      <Panel className="mt-6" title="선택 구의 시계열">
        <div className="space-y-6">
          <SelectedSummary />
          <PriceAndJeonse />
        </div>
      </Panel>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel>
          <ChartBlock
            title="목표 변수: 24개월 변동률의 분포"
            description="정답이 성숙한 구·월 전체. 오른쪽 꼬리가 길고, 하락(0% 미만)도 일부 있습니다."
            footnote={eda.note}
            howToRead={[
              "가로 = 2년(24개월) 변동률 구간, 세로 = 그 구간에 든 구·월 수입니다. 막대가 높을수록 그런 경우가 많았습니다.",
              "0%보다 왼쪽은 2년 뒤 가격이 내린 경우입니다. 오른쪽으로 길게 늘어진 꼬리는 크게 오른 경우가 일부 있었다는 뜻입니다.",
            ]}
            table={
              <DataTable
                caption="히스토그램"
                rows={hist.map((h) => ({ 구간: h.range, 행: h.count }))}
                columns={[
                  { key: "구간", label: "변동률 구간" },
                  { key: "행", label: "구·월 수", align: "right" },
                ]}
                maxHeight={300}
              />
            }
          >
            <ColumnChart data={hist} xKey="bin" valueKey="count" label="구·월 수" xFormatter={(v) => `${v}%`} ariaLabel="24개월 변동률 히스토그램" height={240} />
          </ChartBlock>
        </Panel>
        <Panel>
          <ChartBlock
            title="예측 기준 연도별 변동률 (중앙값과 사분위)"
            description="연도마다 이후 24개월 변동률의 중심과 폭이 크게 달랐습니다."
            howToRead={[
              "가로 = 예측을 시작한 해, 실선 = 그 해에 시작한 구·월들의 2년 변동률 중앙값(가운데 값)입니다.",
              "두 점선 사이에 가운데 절반(1·3사분위)이 들어갑니다. 폭이 넓을수록 구마다 결과가 크게 갈렸습니다.",
              "실선이 0선 아래로 내려간 해에 시작했다면 2년 뒤 대체로 가격이 내렸다는 뜻입니다.",
            ]}
            legend={
              <Legend
                items={[
                  { label: "중앙값", color: t.series[0] },
                  { label: "1·3사분위", color: t.neutral, kind: "dash" },
                ]}
              />
            }
            table={
              <DataTable
                caption="연도별 요약"
                rows={eda.year_summaries.map((y) => ({ 연도: y.year, 행: y.rows, 평균: y.mean, 중앙값: y.median, Q1: y.q25, Q3: y.q75 }))}
                columns={[
                  { key: "연도", label: "연도" },
                  { key: "행", label: "행", align: "right" },
                  { key: "평균", label: "평균(%)", align: "right" },
                  { key: "중앙값", label: "중앙값(%)", align: "right" },
                  { key: "Q1", label: "Q1(%)", align: "right" },
                  { key: "Q3", label: "Q3(%)", align: "right" },
                ]}
              />
            }
          >
            <TimeSeriesChart
              data={eda.year_summaries as unknown as Record<string, unknown>[]}
              xKey="year"
              xFormatter={(v) => v}
              series={[
                { key: "q75", label: "3사분위", color: t.neutral, dash: true },
                { key: "median", label: "중앙값", color: t.series[0] },
                { key: "q25", label: "1사분위", color: t.neutral, dash: true },
              ]}
              refY={0}
              yUnit="%"
              height={240}
              ariaLabel="예측 기준 연도별 24개월 변동률 중앙값과 사분위"
            />
          </ChartBlock>
        </Panel>
      </div>

      <Panel className="mt-6">
        <ChartBlock
          title={
            <>
              변수와 이후 24개월 변동률의 <Term id="spearman" />
            </>
          }
          description="전세가율·거래량은 양(+), 가격 수준·금리 변화는 음(−)의 관계를 보였습니다."
          footnote="구·월 패널과 겹치는 목표 기간 때문에 독립 관측이 아닙니다. 상관은 인과 효과가 아닙니다."
          howToRead={[
            "막대가 오른쪽(+)이면 그 변수가 클수록 이후 2년 변동률도 큰 경향, 왼쪽(−)이면 반대 경향입니다.",
            "막대가 짧을수록(0에 가까울수록) 관계가 약합니다. 함께 움직인다는 뜻일 뿐 원인이라는 뜻은 아닙니다.",
          ]}
        >
          <HBarChart
            data={spear}
            categoryKey="label"
            valueKey="rho"
            refX={0}
            colorFor={(r) => ((r.rho as number) >= 0 ? t.diverge.pos : t.diverge.neg)}
            valueFormatter={(v) => v.toFixed(2)}
            ariaLabel="변수별 Spearman 순위상관"
            domain={[-0.4, 0.4]}
          />
        </ChartBlock>
      </Panel>

      <SeasonalityPanel />
    </>
  );
}
