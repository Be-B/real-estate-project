import { useCallback, useMemo } from "react";
import { HBarChart } from "@/components/charts";
import { Caveat, ChartBlock, DataTable, Panel, Takeaways } from "@/components/common";
import { ReadingGuide, Term } from "@/components/easy";
import { QualityMatrix, type MatrixClass } from "@/components/QualityMatrix";
import { StepHeader } from "@/components/Shell";
import { Segmented } from "@/components/ui/segmented";
import { useChartTheme } from "@/lib/chartTheme";
import { useWorkbench } from "@/lib/context";
import { panelQuality } from "@/lib/derived";
import { fmt } from "@/lib/format";
import { useFilters, useParam } from "@/lib/state";

const PLAN_VS_ACTUAL = [
  {
    항목: "결측 (거래 5건 미만)",
    기획: "인접 월 가격으로 보간하고 결측 표시 변수 추가",
    실제: "보간하지 않고 결측으로 남김 · missing_price 표시. 하락기 자료가 빠지는지 금리 국면별로 점검",
  },
  {
    항목: "이상치",
    기획: "직거래·해제 거래 제외, 구·면적대 그룹 IQR 점검",
    실제: "60㎡ 이상 85㎡ 미만 고정 면적대의 중위 면적당 가격 사용 (중위값이 극단값 영향을 흡수)",
  },
  {
    항목: "중복·정합성",
    기획: "정정 신고 최신 건, 중복 기사 병합, 반복 댓글 제거",
    실제: "제공자 제외·중복 정리로 433,532 → 415,685건. 댓글 없는 달은 0이 아닌 결측",
  },
  {
    항목: "데이터 누수",
    기획: "신고된 거래만, 학습–시험 24개월 간격, 토픽·유형은 학습 구간으로만",
    실제: "공표 지연 1개월 가정, 24개월 정답 성숙 전 행 제외, LDA·K-means는 2019-11까지로 적합",
  },
  {
    항목: "뉴스 희소 구",
    기획: "월 10건 미만 구는 서울 전체 논조 지수 사용",
    실제: "방향 지수만 서울 월 값으로 대체하고 표시. 기사 수는 계속 구 단위",
  },
];

export function Step2Quality() {
  const { bundle, panel } = useWorkbench();
  const t = useChartTheme();
  const { gu } = useFilters();
  const q = panelQuality(panel);
  const [rawView, setView] = useParam("q_view");
  const view = rawView === "news" ? "news" : "price";
  const regimes = bundle.research.diagnostics.quality.by_rate_regime;
  const cut = bundle.research.diagnostics.quality.rate_cutpoints_pct;
  const regimeOrder = ["저금리", "중금리", "고금리"];
  const regimeRows = [...regimes]
    .sort((a, b) => regimeOrder.indexOf(a.rate_regime) - regimeOrder.indexOf(b.rate_regime))
    .map((r) => ({ ...r, label: r.rate_regime, share_pct: r.missing_share * 100 }));
  const high = regimes.find((r) => r.rate_regime === "고금리");
  const low = regimes.find((r) => r.rate_regime === "저금리");
  const mid = regimes.find((r) => r.rate_regime === "중금리");

  const priceClasses: MatrixClass[] = useMemo(
    () => [
      { key: "ok", label: "가격 산출", color: t.ramp[1] },
      { key: "missing", label: "결측 (매매 5건 미만)", color: t.series[1] },
      { key: "uncollected", label: "미수집", color: t.axis },
    ],
    [t],
  );
  const newsClasses: MatrixClass[] = useMemo(
    () => [
      { key: "district", label: "구 자체 방향 지수", color: t.series[0] },
      { key: "seoul", label: "서울 지수로 대체", color: t.ramp[1] },
      { key: "missing", label: "방향 지수 없음", color: t.series[1] },
    ],
    [t],
  );
  const classifyPrice = useCallback(
    (gi: number, mi: number) => {
      if (panel.values.sale_collected?.[gi][mi] !== true) return "uncollected";
      return panel.values.missing_price?.[gi][mi] === true ? "missing" : "ok";
    },
    [panel],
  );
  const classifyNews = useCallback(
    (gi: number, mi: number) => {
      const code = panel.values.tone_source?.[gi][mi];
      const name = typeof code === "number" ? panel.codes.tone_source[code] : "missing";
      return name === "missing" ? "missing" : name.startsWith("seoul") ? "seoul" : "district";
    },
    [panel],
  );

  return (
    <>
      <StepHeader n={2} />
      <Takeaways
        items={[
          {
            figure: `${fmt.int(q.rows)} 구·월`,
            text: `${q.districts}개 구 × ${q.months}개월 격자에 빈칸 없이 행을 만들었습니다. 수집된 빈 월은 거래 0건, 미수집은 결측입니다.`,
            source: "구·월 패널",
          },
          {
            figure: `가격 결측 ${q.missingPrice}행 (${fmt.pct2((100 * q.missingPrice) / q.rows)})`,
            text: `결측 ${q.missingPrice}행은 모두 매매 5건 미만 월입니다. 보간하지 않고 비워 두었습니다.`,
            source: "구·월 패널 · 결측·거래 건수",
          },
          {
            figure: `${fmt.share2(low?.missing_share)} → ${fmt.share2(mid?.missing_share)}·${fmt.share2(high?.missing_share)}`,
            text: "저금리 국면보다 중·고금리 국면에서 가격 결측 비율이 높았습니다. 기술 통계이며 MNAR을 입증하지 않습니다.",
            source: "연구 진단 · 품질",
          },
          {
            figure: `서울 대체 ${fmt.pct2((100 * q.seoulFallback) / q.rows)}`,
            text: (
              <>
                구별 기사 10건 미만이라 <Term id="seoulFallback">서울 월 방향 지수</Term>를 쓴 구·월 비율입니다. 방향 지수가 없는 구·월은 {fmt.pct2((100 * q.newsMissing) / q.rows)}입니다.
              </>
            ),
            source: "구·월 패널 · 방향 지수 출처",
          },
        ]}
      />

      <Panel
        className="mt-8"
        title="구 × 월 품질 지도"
        description="한 칸이 한 구·월입니다. 세로는 25개 구, 가로는 2014-01부터 154개월입니다."
        actions={
          <Segmented
            label="표시할 품질 항목"
            value={view}
            onValueChange={(v) => setView(v === "price" ? null : v)}
            options={[
              { value: "price", label: "가격 결측" },
              { value: "news", label: "뉴스 방향 지수 출처" },
            ]}
            className="w-full sm:w-80"
          />
        }
      >
        <ReadingGuide
          className="mb-4"
          items={[
            "작은 칸 하나 = 한 구의 한 달입니다. 한 줄이 한 구이고, 왼쪽에서 오른쪽으로 시간이 흐릅니다.",
            view === "price"
              ? "‘가격 결측’ 색 칸은 그 달 매매가 5건 미만이라 가격을 일부러 비워 둔 곳입니다. 특정 시기에 몰려 있는지 보세요."
              : "‘서울 지수로 대체’ 색이 대부분이면, 그 구·월의 뉴스 값은 구 자체가 아니라 서울 전체 값이라는 뜻입니다.",
            "위의 단추로 ‘가격 결측’과 ‘뉴스 방향 지수 출처’를 바꿔 볼 수 있습니다.",
          ]}
        />
        {view === "price" ? (
          <QualityMatrix panel={panel} classify={classifyPrice} classes={priceClasses} selectedGu={gu} ariaLabel="구·월별 가격 산출 상태 격자" />
        ) : (
          <QualityMatrix panel={panel} classify={classifyNews} classes={newsClasses} selectedGu={gu} ariaLabel="구·월별 뉴스 방향 지수 출처 격자" />
        )}
      </Panel>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <Panel>
          <ChartBlock
            title="금리 국면별 가격 결측 비율"
            description={`기준금리 ${cut[0]}% 미만 저금리, ${cut[0]}–${cut[1]}% 중금리, ${cut[1]}% 이상 고금리.`}
            footnote={bundle.research.diagnostics.quality.note}
            howToRead={[
              "막대 길이 = 그 금리 시기의 구·월 가운데 가격이 빈칸인 비율입니다. 길수록 빈칸이 많습니다.",
              "고금리 막대가 길면 ‘거래가 끊긴 시기’에 자료가 더 비어 있다는 신호입니다. 원인을 증명하지는 않습니다.",
            ]}
            table={
              <DataTable
                caption="금리 국면별 결측"
                rows={regimeRows.map((r) => ({ 국면: r.rate_regime, 행: r.rows, 결측: r.missing_prices, 비율: fmt.share2(r.missing_share) }))}
                columns={[
                  { key: "국면", label: "국면" },
                  { key: "행", label: "구·월 행", align: "right" },
                  { key: "결측", label: "결측", align: "right" },
                  { key: "비율", label: "결측 비율", align: "right" },
                ]}
              />
            }
          >
            <HBarChart data={regimeRows} categoryKey="label" valueKey="share_pct" valueFormatter={(v) => `${v.toFixed(2)}%`} ariaLabel="금리 국면별 가격 결측 비율" categoryWidth={64} domain={[0, 4]} />
          </ChartBlock>
        </Panel>
        <Panel title="기획한 전처리와 실제 처리" description="기획안 §3.3의 계획과 구현 결과가 다른 곳을 그대로 밝힙니다.">
          <DataTable
            caption="전처리 계획과 실제"
            rows={PLAN_VS_ACTUAL}
            columns={[
              {
              key: "항목",
              label: "항목",
              className: "font-medium whitespace-nowrap",
              render: (r) => (r.항목 === "데이터 누수" ? <Term id="leakage" /> : r.항목 === "뉴스 희소 구" ? <Term id="seoulFallback">뉴스 희소 구</Term> : r.항목),
            },
              { key: "기획", label: "기획안" },
              { key: "실제", label: "실제 처리" },
            ]}
          />
        </Panel>
      </div>

      <Caveat className="mt-6" title="결측을 메우지 않은 이유">
        저거래 월의 가격을 인접 월로 채우면 거래가 끊기는 하락기 자료가 실제보다 매끈해집니다. 가격 계산은 매매·순수 전세 각각 5건 이상일 때만 하고, 결측 월은 결측으로
        남겨 변동률 정답 계산에 쓰지 않습니다.
      </Caveat>
    </>
  );
}
