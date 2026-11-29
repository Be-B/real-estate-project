/**
 * Exploratory blocks for the proposal items that were not done in the first release
 * (plan_tests, feature_groups, eda_extras, youtube_llm). Every number is derived from
 * the bundle in lib/derived.ts; each component returns null when its block is absent.
 */
import { useMemo } from "react";
import { ColumnChart, HBarChart, TimeSeriesChart } from "@/components/charts";
import { Caveat, ChartBlock, DataTable, KeyValueList, Legend, Panel, Stat, Takeaways } from "@/components/common";
import { IntervalPlot, type IntervalRow } from "@/components/IntervalPlot";
import { ReadingGuide, Term } from "@/components/easy";
import { Badge } from "@/components/ui/badge";
import { Disclosure } from "@/components/ui/disclosure";
import { useChartTheme } from "@/lib/chartTheme";
import { useWorkbench } from "@/lib/context";
import { FEATURE_LABELS } from "@/lib/data";
import {
  ciAboveZero,
  ciBelowZero,
  ciPendingText,
  directionSummary,
  dongMatchingSummary,
  effectBoundsSummary,
  eventStudySummary,
  EVENT_LABELS,
  featureAdditionsSummary,
  featureGroupSummary,
  formalTestsSummary,
  kpiSummary,
  locationMatchingSummary,
  MEASURE_LABELS,
  newsOnlyLocationSummary,
  opinionOnlySummary,
  rq3Summary,
  searchTrendsSummary,
  seasonalitySummary,
  seoulTimeSeriesSummary,
  shapSummary,
  sopmiSummary,
  TS_PERIOD_LABELS,
  type TsMeasure,
  type TsPeriod,
  youtubeLlmSummary,
  youtubeLlmVsProxy,
} from "@/lib/derived";
import { fmt, monthLabel } from "@/lib/format";
import { SIGNAL_CAVEATS, signalSearchSummary, SS_FAVORS, SS_MEASURES, SS_SUBGROUPS, SS_TARGETS, survivorVerdict } from "@/lib/signalSearch";

const MODELS = ["선형회귀", "랜덤포레스트", "XGBoost"];
const H2 = "flex flex-wrap items-center gap-2 text-xl font-semibold tracking-[-0.015em] text-ink";
const clean = (v: number) => (Math.abs(v) < 1e-9 ? 0 : v);
const toneOf = (ci: [number, number] | null | undefined) => (ciBelowZero(ci) ? ("emphasis" as const) : ciAboveZero(ci) ? ("worse" as const) : ("muted" as const));
const ciText = (ci: [number, number] | null | undefined, d = 3) => (ci ? fmt.ci(ci.map(clean) as [number, number], d) : "구간 보류");

/* ================= Step 3: seasonality ================= */

export function SeasonalityPanel() {
  const { bundle } = useWorkbench();
  const t = useChartTheme();
  const s = seasonalitySummary(bundle.eda_extras);
  if (!s) return null;
  const price = s.pricePct.map((m) => ({ m: String(m.month), pct: Number(m.pct.toFixed(2)) }));
  const trade = s.tradePct.map((m) => ({ m: String(m.month), pct: Number(m.pct.toFixed(1)) }));
  const range = s.s.series;
  return (
    <section className="mt-10" aria-labelledby="stl-title">
      <h2 id="stl-title" className={H2}>
        계절성: 가격은 약하고 거래는 뚜렷 <Badge tone="caution">탐색적 · 서술용</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        {monthLabel(range.start)}~{monthLabel(range.end)} 서울 월별 가격 중앙값(25개 구의 면적당 가격 중앙값)과 월별 거래 수 합계를 <Term id="stl">STL</Term>(주기 12, robust)로 추세·계절·잔차로 나눴습니다. 예측 피처로 쓰지 않은 설명용 분석입니다.
      </p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="가격 · 추세 강도" value={fmt.d3(s.priceTrend)} note="1에 가까울수록 추세가 변동 대부분을 설명" />
        <Stat label="가격 · 계절 강도" value={fmt.d3(s.priceSeasonal)} note="계절성이 약함" />
        <Stat label="가격 변동률 달 효과 (Kruskal–Wallis)" value={`p = ${fmt.d3(s.kwP)}`} note={`H = ${fmt.d2(s.kwH)} · ${s.kwSignificant ? "5% 수준에서 유의" : "5% 수준에서 유의하지 않음"}`} />
        <Stat label="거래 수(로그) · 계절 강도" value={fmt.d3(s.tradeSeasonal)} note={`보조 검정 p = ${fmt.d3(s.tradeKwP)}`} />
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel>
          <ChartBlock
            title="달별 가격 계절 성분 (평균 가격 대비 %)"
            description={`계절 강도 ${fmt.d3(s.priceSeasonal)}로 약합니다. 가격 수준은 계절보다 추세로 움직였습니다(추세 강도 ${fmt.d3(s.priceTrend)}).`}
            footnote="막대는 STL 계절 성분을 달별로 평균해 평균 가격 대비 %로 바꾼 값입니다."
            howToRead={[
              "막대 하나 = 한 달(1월~12월). 위로 솟으면 그 달 가격이 한 해 흐름보다 조금 높고, 아래면 조금 낮다는 뜻입니다.",
              "막대가 모두 0 근처로 아주 짧으면 계절 영향이 거의 없다는 뜻입니다.",
            ]}
            table={
              <DataTable
                caption="가격 계절 성분"
                rows={price.map((r) => ({ 달: `${r.m}월`, 성분: r.pct }))}
                columns={[
                  { key: "달", label: "달" },
                  { key: "성분", label: "평균 가격 대비(%)", align: "right", render: (r) => fmt.signed2(r["성분"] as number) },
                ]}
              />
            }
          >
            <ColumnChart data={price} xKey="m" valueKey="pct" label="계절 성분(%)" xFormatter={(v) => `${v}월`} ariaLabel="달별 가격 계절 성분" height={230} color={t.series[0]} gap={6} />
          </ChartBlock>
        </Panel>
        <Panel>
          <ChartBlock
            title="달별 거래 수 계절 성분 (근사 %)"
            description={`거래는 ${s.tradeLowest.month}월에 가장 적고(${fmt.pct1(s.tradeLowest.pct)}) ${s.tradeHighest.month}월에 가장 많았습니다(+${fmt.pct1(s.tradeHighest.pct)}). 겨울에 적고 6~7월에 많았습니다.`}
            footnote="로그 거래 수의 계절 성분을 %로 근사한 값입니다. 최근 월 거래 수는 신고 기한 때문에 덜 집계됐을 수 있습니다."
            howToRead={[
              "막대 하나 = 한 달. 아래로 긴 달은 거래가 평소보다 적고, 위로 긴 달은 많았던 달입니다.",
              "가격 그림보다 막대가 훨씬 길면, 거래 수는 가격과 달리 계절을 탄다는 뜻입니다.",
            ]}
            table={
              <DataTable
                caption="거래 수 계절 성분"
                rows={trade.map((r) => ({ 달: `${r.m}월`, 성분: r.pct }))}
                columns={[
                  { key: "달", label: "달" },
                  { key: "성분", label: "근사 %", align: "right", render: (r) => fmt.signed2(r["성분"] as number) },
                ]}
              />
            }
          >
            <ColumnChart data={trade} xKey="m" valueKey="pct" label="계절 성분(%)" xFormatter={(v) => `${v}월`} ariaLabel="달별 거래 수 계절 성분" height={230} color={t.series[2]} gap={6} />
          </ChartBlock>
        </Panel>
      </div>
      <Caveat className="mt-4" title="읽는 법">
        {bundle.eda_extras?.seasonality.limitations.join(" ")} 달별 Kruskal–Wallis는 자기상관을 무시하므로 p값은 참고용입니다.
      </Caveat>
    </section>
  );
}

/* ================= Step 4: YouTube comments labeled by the LLM ================= */

const YT_LABELS = ["낙관", "중립", "비관"] as const;

export function YoutubeLlmMeasurePanel() {
  const { bundle } = useWorkbench();
  const t = useChartTheme();
  const y = youtubeLlmSummary(bundle.youtube_llm);
  const vs = useMemo(() => youtubeLlmVsProxy(bundle), [bundle]);
  if (!y) return null;
  const { comments: c, llm_agreement: ag } = y.y;
  const cm = ag.confusion;
  const colors = { 낙관: t.series[0], 중립: t.neutral, 비관: t.series[1] };
  return (
    <section className="mt-10" aria-labelledby="ytllm-title">
      <h2 id="ytllm-title" className={H2}>
        유튜브 댓글 · LLM 라벨 <Badge tone="caution">탐색적 · 사람 검증 전</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        위 교차 언어 대리 지표를 대신해, {y.y.model.id}가 댓글 {fmt.int(c.labeled)}건 전부에 주택가격 방향(낙관·중립·비관)을 붙였습니다. 월 지수는 뉴스 LLM 지수와 같은 규칙(낙관 − 비관 비율)이며 댓글 {y.y.coverage.min_comments}건 미만인 달은 비웁니다.
      </p>
      <div role="note" className="mt-4 rounded-2xl border-2 border-caution-line bg-caution-bg p-5 text-caution">
        <p className="text-lg font-semibold leading-snug">{y.y.notice}</p>
        <p className="mt-2 text-sm">
          측정 이름 <code className="font-semibold">{y.y.measurement}</code> · 주택가격 방향 검증 여부: {y.y.validated_housing_optimism ? "예" : "아니오"} · 사람 라벨:{" "}
          {y.y.human_validation.labeled ? "완료" : `미실행 (${fmt.int(y.y.human_validation.sample_rows)}건 표본 준비)`}
        </p>
      </div>
      <div className="mt-6 grid gap-3 sm:grid-cols-3">
        <Stat label="라벨을 붙인 댓글" value={`${fmt.int(c.labeled)}건`} note={`분석 구간 ${fmt.int(c.in_period)}건 중 · 실패 ${fmt.int(c.unlabeled)}건`} />
        <Stat label="LLM 간 일치도 (κ)" value={fmt.d3(ag.cohen_kappa)} note={`일치율 ${fmt.share1(ag.agreement)} · ${ag.n_pairs}건 · Sonnet vs Opus, 사람 검증 아님`} />
        <Stat label="사용 가능한 달" value={`${y.months}개월`} note={`${monthLabel(y.first ?? "")}~${monthLabel(y.last ?? "")} · 사용 댓글 ${fmt.int(y.y.coverage.usable_comments)}건`} />
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Panel>
          <ChartBlock
            title="월별 댓글 지수: LLM 라벨 대 기존 대리 지표"
            description={`두 지수의 상관은 r = ${fmt.d2(vs.r)} (겹치는 ${vs.pairedMonths}개월). 같은 댓글을 다른 방식으로 읽은 값이라 서로 비슷해야 하지만, 어느 쪽이 맞는지는 사람 라벨이 있어야 압니다.`}
            legend={
              <Legend
                items={[
                  { label: "LLM 라벨 지수", color: t.series[0] },
                  { label: "기존 대리 지표(교차 언어 모델)", color: t.neutral, kind: "dash" },
                ]}
              />
            }
            table={
              <DataTable
                caption="월별 댓글 지수"
                rows={vs.rows.map((r) => ({ 월: r.month, LLM: r.llm, 대리: r.proxy, 댓글: r.count }))}
                columns={[
                  { key: "월", label: "월" },
                  { key: "LLM", label: "LLM 지수", align: "right" },
                  { key: "대리", label: "기존 대리 지표", align: "right" },
                  { key: "댓글", label: "사용 댓글 수", align: "right" },
                ]}
                maxHeight={320}
              />
            }
          >
            <TimeSeriesChart
              data={vs.rows}
              series={[
                { key: "proxy", label: "기존 대리 지표", color: t.neutral, dash: true },
                { key: "llm", label: "LLM 지수", color: t.series[0] },
              ]}
              height={240}
              refY={0}
              yDomain={[-1, 1]}
              yTicks={[-1, -0.5, 0, 0.5, 1]}
              ariaLabel="월별 유튜브 댓글 LLM 지수와 기존 대리 지표"
            />
          </ChartBlock>
        </Panel>
        <Panel title="LLM이 붙인 라벨" description={`${fmt.int(y.labelTotal)}개 댓글. 중립이 대부분입니다.`}>
          <div className="flex h-8 w-full gap-[2px] overflow-hidden rounded-md" aria-hidden>
            {YT_LABELS.map((k) => (
              <span key={k} className="block h-full" style={{ width: `${(100 * c.label_counts[k]) / y.labelTotal}%`, background: colors[k] }} />
            ))}
          </div>
          <ul className="mt-4 space-y-2 text-sm">
            {YT_LABELS.map((k) => (
              <li key={k} className="flex items-center justify-between gap-3">
                <span className="flex items-center gap-2 text-ink-2">
                  <span className="inline-block size-2.5 rounded-[3px]" style={{ background: colors[k] }} aria-hidden />
                  {k}
                </span>
                <span className="tnum text-ink">
                  <strong>{fmt.int(c.label_counts[k])}</strong> <span className="text-muted">({fmt.share1(c.label_counts[k] / y.labelTotal)})</span>
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-5 border-t border-line pt-4">
            <KeyValueList items={[["라벨 모델", <span className="break-all">{y.y.model.id}</span>], ["확인 모델", <span className="break-all">{y.y.model.check_model}</span>]]} />
          </div>
        </Panel>
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel
          title="LLM 간 일치도: Sonnet vs Opus"
          description={`블라인드 ${ag.n_pairs}건. 일치율 ${fmt.share1(ag.agreement)}, κ ${fmt.d3(ag.cohen_kappa)} (사전 기준 ${fmt.d1(ag.threshold)} 이상). 낙관↔비관이 정반대로 갈린 것은 ${y.opposite}건입니다.`}
        >
          <DataTable
            caption="Sonnet 라벨(행) 대 Opus 라벨(열) 건수"
            rows={YT_LABELS.map((r) => ({ Sonnet: r, 낙관: cm[r]?.["낙관"] ?? 0, 중립: cm[r]?.["중립"] ?? 0, 비관: cm[r]?.["비관"] ?? 0 }))}
            columns={[
              { key: "Sonnet", label: "Sonnet ↓ / Opus →" },
              { key: "낙관", label: "낙관", align: "right" },
              { key: "중립", label: "중립", align: "right" },
              { key: "비관", label: "비관", align: "right" },
            ]}
          />
          <p className="mt-3 text-xs text-muted">같은 회사의 두 모델이 서로 일치한다는 뜻이지 라벨이 맞다는 증거가 아닙니다. 사람 300건 라벨링이 이 연구에 남은 마지막 기획안 항목입니다.</p>
        </Panel>
        <Caveat title="한계">
          관련도 순 검색으로 고른 20개 채널의 상위 댓글이라 확률 표본이나 전체 여론이 아닙니다. LLM이 이후 가격 흐름을 알고 있을 가능성도 배제하지 못합니다. 이 지수의 예측 효과는 6단계에서 봅니다.
        </Caveat>
      </div>
    </section>
  );
}

/* ================= Step 6: YouTube LLM Y1 ================= */

export function YoutubeLlmModelPanel() {
  const { bundle } = useWorkbench();
  const y = youtubeLlmSummary(bundle.youtube_llm);
  if (!y) return null;
  const rowsFor = (h: NonNullable<typeof y.h6>): IntervalRow[] =>
    [...h.y1_vs_b1]
      .sort((a, b) => MODELS.indexOf(a.model) - MODELS.indexOf(b.model))
      .map((c) => ({
        label: `Y1 ${c.model}`,
        sub: `vs B1 · ${c.months}개월 · 블록 ${c.effective_nonoverlap_blocks}개`,
        value: c.mean_error_difference_pp,
        ci: c.ci_95,
        pending: ciPendingText(c),
        tone: toneOf(c.ci_95),
      }));
  return (
    <section className="mt-10" aria-labelledby="y1llm-title">
      <h2 id="y1llm-title" className={H2}>
        보조 실험 <Term id="y1" />: 댓글 LLM 라벨 지수 <Badge tone="caution">탐색적</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        위 보조 실험과 같은 설계(시험 시작 {monthLabel(y.h6?.test_start ?? "")}, 공표 지연 1개월)에서 댓글 지수만 LLM 라벨 지수로 바꿨습니다. 오차 차이는 Y1 − B1이며 음수면 Y1이 낫습니다.
      </p>
      <Takeaways
        items={[
          {
            figure: y.anyBetter6 ? "6개월 · 일부 개선" : "6개월 · 개선 없음",
            text: `선형회귀 ${fmt.pp3(y.six.find((m) => m.model === "선형회귀")?.mean_error_difference_pp)}, 랜덤포레스트 ${fmt.pp3(y.six.find((m) => m.model === "랜덤포레스트")?.mean_error_difference_pp)}로 구간이 0을 포함했습니다.`,
            source: "댓글 LLM 지수 · Y1 − B1 (6개월)",
          },
          {
            figure: `XGBoost ${fmt.pp3(y.xgb6?.mean_error_difference_pp)}`,
            text: `구간 ${ciText(y.xgb6?.ci_95)}로 0보다 커서 ${y.anyWorse6 ? "댓글 지수를 더하자 오히려 유의하게 나빠졌습니다" : "차이가 확인되지 않았습니다"}.`,
            source: "댓글 LLM 지수 · Y1 − B1 (6개월)",
          },
          {
            figure: y.h12Pending ? "12개월 · 구간 보류" : "12개월",
            text: y.h12 ? `비중첩 블록이 ${y.h12.y1_vs_b1[0]?.effective_nonoverlap_blocks}개뿐이라 신뢰구간을 만들지 않았습니다.` : "",
            source: "댓글 LLM 지수 · Y1 − B1 (12개월)",
          },
        ]}
      />
      <Panel className="mt-6" title="Y1 − B1 오차 차이와 95% 블록 구간">
        <div className="space-y-6">
          {y.h6 && (
            <div>
              <h3 className="text-sm font-semibold text-ink">
                6개월 예측 · 시험 {monthLabel(y.h6.test_start)}–{monthLabel(y.h6.test_end)} ({fmt.int(y.h6.n_test)}행)
              </h3>
              <div className="mt-2">
                <IntervalPlot ariaLabel="6개월 댓글 LLM 지수 Y1과 B1의 오차 차이" negativeLabel="Y1이 나음" positiveLabel="B1이 나음" digits={3} rows={rowsFor(y.h6)} />
              </div>
            </div>
          )}
          {y.h12 && (
            <div>
              <h3 className="text-sm font-semibold text-ink">
                12개월 예측 · 시험 {monthLabel(y.h12.test_start)}–{monthLabel(y.h12.test_end)} ({fmt.int(y.h12.n_test)}행)
              </h3>
              <div className="mt-2">
                <IntervalPlot ariaLabel="12개월 댓글 LLM 지수 Y1과 B1의 오차 차이, 구간 보류" negativeLabel="Y1이 나음" positiveLabel="B1이 나음" digits={3} rows={rowsFor(y.h12)} />
              </div>
            </div>
          )}
        </div>
        <Disclosure title="B1 · Y1 MAE 표 보기" className="mt-4">
          <DataTable
            caption="B1과 Y1의 MAE"
            rows={MODELS.map((m) => ({
              모델: m,
              B1: y.h6?.mae.find((r) => r.model === m && r.feature_group === "B1")?.mae_pp ?? null,
              Y1: y.h6?.mae.find((r) => r.model === m && r.feature_group === "Y1")?.mae_pp ?? null,
            }))}
            columns={[
              { key: "모델", label: "6개월 모델" },
              { key: "B1", label: "B1 MAE(%p)", align: "right", render: (r) => fmt.d3(r["B1"] as number) },
              { key: "Y1", label: "Y1 MAE(%p)", align: "right", render: (r) => fmt.d3(r["Y1"] as number) },
            ]}
          />
        </Disclosure>
      </Panel>
      <p className="mt-3 text-xs text-muted">{y.y.notice} 다중 비교를 보정하지 않았습니다.</p>
    </section>
  );
}

/* ================= Step 6: B0c / B0p ================= */

export function FeatureGroupsPanel({ months }: { months: number }) {
  const { bundle } = useWorkbench();
  const g = featureGroupSummary(bundle.feature_groups, months);
  if (!g) return null;
  const events = g.h.B0p.policy_events;
  const rows = (cs: ({ model: string; mean_error_difference_pp: number; ci_95?: [number, number] | null; paired_rows?: number; effective_nonoverlap_blocks?: number } & Record<string, unknown>)[], group: string): IntervalRow[] =>
    [...cs]
      .sort((a, b) => MODELS.indexOf(a.model) - MODELS.indexOf(b.model))
      .map((c) => ({
        label: `${group} ${c.model}`,
        sub: `vs B0 · ${fmt.int(c.paired_rows)}행 · 블록 ${c.effective_nonoverlap_blocks}개`,
        value: clean(c.mean_error_difference_pp),
        ci: c.ci_95 ? (c.ci_95.map(clean) as [number, number]) : null,
        pending: ciPendingText(c),
        tone: toneOf(c.ci_95),
      }));
  const maeRows = MODELS.map((m) => {
    const get = (run: typeof g.h.B0p, grp: string) => run.metrics.find((r) => r.model === m && r.feature_group === grp)?.mae_pp ?? null;
    return { 모델: m, S0: get(g.h.B0p, "S0"), B0: get(g.h.B0p, "B0"), B0c: get(g.h.B0c, "B0c"), B0p: get(g.h.B0p, "B0p") };
  });
  const hasCi = !!g.p.xgb?.ci_95;
  const treesWorse = g.b0pTreeMae.xgb !== null && g.b0pTreeMae.rf !== null && g.meanMae !== null && Math.min(g.b0pTreeMae.xgb, g.b0pTreeMae.rf) > g.meanMae;
  return (
    <section className="mt-10" aria-labelledby="fg-title">
      <h2 id="fg-title" className={H2}>
        군집 번호·정책 이벤트 피처 (<Term id="b0c" />, <Term id="b0p" />) <Badge tone="caution">탐색적 · {months}개월 예측</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        B0에 피처를 하나씩 더해 같은 모델끼리 비교했습니다. B0c는 마지막 학습 정답 공표 월(시험 시작 직전)까지로만 적합한 구 유형, B0p는 직전 정책 대책 이후 경과 개월과 대책 방향입니다. 오차 차이는 (B0c 또는 B0p) − B0이며 음수면 새 피처가 낫습니다.
      </p>
      {months === 6 && hasCi ? (
        <Takeaways
          items={[
            {
              figure: `B0c · XGBoost ${fmt.pp3(g.c.xgb?.mean_error_difference_pp)}`,
              text: `구 유형 번호를 더해도 차이가 없었습니다(XGBoost ${ciText(g.c.xgb?.ci_95)}). 랜덤포레스트는 ${fmt.pp3(g.c.rf?.mean_error_difference_pp)}로 통계적으로는 유의하지만 0.01%p 수준이고, 선형회귀는 유형 더미가 구 더미의 합이라 정확히 0입니다.`,
              source: "군집 번호 피처 · holdout B0c − B0",
            },
            {
              figure: `B0p · XGBoost ${fmt.pp3(g.p.xgb?.mean_error_difference_pp)}`,
              text: `정책 변수로 B0 트리의 오차는 줄었습니다(XGBoost ${ciText(g.p.xgb?.ci_95)}, 랜덤포레스트 ${fmt.pp3(g.p.rf?.mean_error_difference_pp)} ${ciText(g.p.rf?.ci_95)}). 선형회귀는 ${fmt.pp3(g.p.lin?.mean_error_difference_pp)} ${ciText(g.p.lin?.ci_95)}로 확인되지 않았습니다.`,
              source: "정책 이벤트 피처 · holdout B0p − B0",
            },
            {
              figure: treesWorse ? "그래도 과거 평균보다 나쁨" : "과거 평균과 비교",
              text: `B0p 트리의 MAE는 XGBoost ${fmt.d2(g.b0pTreeMae.xgb)}, 랜덤포레스트 ${fmt.d2(g.b0pTreeMae.rf)}로 과거 평균(${fmt.d2(g.meanMae)})과 S0(${g.s0Mae.map((v) => fmt.d1(v)).join("~")})보다 크게 나빴습니다. 큰 실패를 일부 줄였을 뿐 쓸 만한 모델이 되지는 못했습니다.`,
              source: "정책 이벤트 피처 · MAE (%p)",
            },
          ]}
        />
      ) : (
        <Caveat className="mt-4" tone="info">
          {months}개월 시험은 비중첩 블록이 부족해 신뢰구간을 보류했습니다. 아래 점추정은 부호도 모델마다 엇갈려 효과를 말하지 않습니다.
        </Caveat>
      )}
      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Panel title="B0c − B0 (holdout)" description="구 유형 번호의 효과">
          <IntervalPlot ariaLabel={`${months}개월 B0c와 B0의 오차 차이`} negativeLabel="B0c가 나음" positiveLabel="B0가 나음" digits={3} rows={rows(g.h.B0c.holdout_vs_b0.models, "B0c")} />
          {g.clusterFoldKs.length > 0 && (
            <p className="mt-3 text-xs text-muted">
              학습 구간마다 군집 수를 다시 골라 반복 검증 {g.clusterFoldKs.length}개 구간의 유형 수는 {g.clusterFoldKs.join("·")}입니다. 일부는 4유형이었습니다.
            </p>
          )}
        </Panel>
        <Panel title="B0p − B0 (holdout)" description="정책 이벤트의 효과">
          <IntervalPlot ariaLabel={`${months}개월 B0p와 B0의 오차 차이`} negativeLabel="B0p가 나음" positiveLabel="B0가 나음" digits={3} rows={rows(g.h.B0p.holdout_vs_b0.models, "B0p")} />
        </Panel>
      </div>
      <Panel className="mt-6" title="시험 이전 반복 검증 (합산): B0p − B0" description={`반복 검증 ${g.h.B0p.rolling.eligible_folds}회를 합친 비교입니다. 2022년 이후 시험을 쓰지 않았습니다.`}>
        <IntervalPlot ariaLabel={`${months}개월 반복 검증에서 B0p와 B0의 오차 차이`} negativeLabel="B0p가 나음" positiveLabel="B0가 나음" digits={3} rows={rows(g.h.B0p.rolling.pooled_vs_b0.models, "B0p")} />
        <Disclosure title="holdout MAE 표 보기" className="mt-4">
          <DataTable
            caption={`${months}개월 holdout MAE`}
            rows={[...maeRows, { 모델: "과거 평균 (기준선)", S0: g.meanMae, B0: null, B0c: null, B0p: null }]}
            columns={[
              { key: "모델", label: "모델" },
              ...(["S0", "B0", "B0c", "B0p"] as const).map((k) => ({ key: k, label: `${k} MAE(%p)`, align: "right" as const, render: (r: Record<string, unknown>) => fmt.d3(r[k] as number | null) })),
            ]}
          />
        </Disclosure>
      </Panel>
      {events && (
        <Caveat className="mt-6" title="정책 이벤트는 공식 자료에서 직접 확인한 목록입니다">
          국토교통부·정책브리핑 공식 페이지에서 발표일과 제목을 확인한 정부 주택시장 대책 {events.events}건(대부분 전국 단위, 일부 서울·수도권 지정 패키지 포함; 금융위원회 가계부채 대책 포함)({events.first_announced_date.slice(0, 7)}~{events.last_announced_date.slice(0, 7)}; 강화 {events.direction_counts.tighten}, 완화 {events.direction_counts.ease}, 공급 {events.direction_counts.supply})을 쓰고, 발표 다음 달부터 반영했습니다. 목록은 docs/policy-events.md에 있습니다. 2022년 이후 시험을 본 뒤의 탐색적 비교이고 다중 비교를 보정하지 않았습니다.
        </Caveat>
      )}
    </section>
  );
}

/* ================= Step 6: SHAP ================= */

export function ShapPanel() {
  const { bundle } = useWorkbench();
  const t = useChartTheme();
  const s = shapSummary(bundle.eda_extras);
  if (!s) return null;
  const data = s.ranking.map((r) => ({ ...r, label: FEATURE_LABELS[r.feature] ?? r.feature }));
  const isNews = (f: unknown) => f === "news_tone" || f === "news_count";
  const sh = s.sh;
  return (
    <section className="mt-10" aria-labelledby="shap-title">
      <h2 id="shap-title" className={H2}>
        <Term id="shap" />: 모델은 무엇에 기댔나 <Badge tone="caution">설명용 · 인과 아님</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        {sh.horizon_months}개월 주 실행의 {sh.model} {sh.feature_group}를 같은 설정으로 다시 학습했고 holdout 예측이 저장된 예측과 {sh.refit_check.max_abs_difference === 0 ? "정확히 같았습니다(최대 차이 0)" : `최대 ${sh.refit_check.max_abs_difference}%p 달랐습니다`}. 값은 holdout {fmt.int(sh.holdout.rows)}행의 평균 |SHAP|, 단위는 24개월 변동률 예측에 대한 기여({`%p`})입니다.
      </p>
      <Takeaways
        items={[
          {
            figure: s.top3.map((r) => FEATURE_LABELS[r.feature] ?? r.feature).join(" · "),
            text: `평균 |SHAP|이 가장 큰 세 변수(${s.top3.map((r) => fmt.d2(r.mean_abs_shap_pp)).join(", ")}). 모델은 과거 가격 흐름과 금리에 주로 기댔습니다.`,
            source: "SHAP · holdout 평균 |SHAP|",
          },
          {
            figure: `뉴스 논조 ${s.news?.rank}위`,
            text: `평균 |SHAP| ${fmt.d2(s.news?.mean_abs_shap_pp)}로 중간 순위이고, 뉴스 기사 수는 ${fmt.d2(s.count?.mean_abs_shap_pp)}로 거의 쓰이지 않았습니다.`,
            source: "SHAP · holdout 평균 |SHAP|",
          },
          {
            figure: s.inverse ? "역방향 관계" : "논조와 기여의 관계",
            text: s.inverse
              ? `논조가 낮은 해일수록 예측을 올리고 높은 해일수록 내렸습니다(${s.years.map((y) => `${y.origin_year}년 ${fmt.signed2(y.news_tone_mean_shap_pp)}%p`).join(", ")}). 모델 설명이지 인과가 아닙니다.`
              : `연도별 평균 SHAP: ${s.years.map((y) => `${y.origin_year}년 ${fmt.signed2(y.news_tone_mean_shap_pp)}%p`).join(", ")}. 모델 설명이지 인과가 아닙니다.`,
            source: "SHAP · 예측 기준 연도별 뉴스 논조",
          },
        ]}
      />
      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <Panel>
          <ChartBlock
            title="변수별 평균 |SHAP| (%p)"
            description="뉴스 변수는 강조색입니다."
            footnote={sh.limitations[1]}
            howToRead={[
              "막대 길이 = 그 변수가 예측값을 평균적으로 얼마나 움직였는지(%p, 올렸는지 내렸는지는 무시)입니다. 길수록 모델이 많이 기댄 변수입니다.",
              "‘많이 기댔다’는 ‘예측이 맞았다’나 ‘원인이다’와 다릅니다. 이 모델 자체가 과거 평균보다 많이 틀렸습니다.",
            ]}
            table={
              <DataTable
                caption="SHAP 순위"
                rows={s.ranking.map((r) => ({ 순위: r.rank, 변수: FEATURE_LABELS[r.feature] ?? r.feature, 평균절대: r.mean_abs_shap_pp, 평균: r.mean_shap_pp }))}
                columns={[
                  { key: "순위", label: "순위", align: "right" },
                  { key: "변수", label: "변수" },
                  { key: "평균절대", label: "평균 |SHAP|", align: "right", render: (r) => fmt.d2(r["평균절대"] as number) },
                  { key: "평균", label: "평균 SHAP", align: "right", render: (r) => fmt.signed2(r["평균"] as number) },
                ]}
              />
            }
          >
            <HBarChart data={data} categoryKey="label" valueKey="mean_abs_shap_pp" colorFor={(r) => (isNews(r.feature) ? t.series[1] : t.series[0])} valueFormatter={(v) => v.toFixed(2)} categoryWidth={120} ariaLabel="변수별 holdout 평균 절대 SHAP" />
          </ChartBlock>
        </Panel>
        <Panel title="뉴스 논조의 평균 SHAP, 예측 기준 연도별" description="평균 논조가 낮은 해에 기여가 가장 큽니다.">
          <DataTable
            caption="뉴스 논조 SHAP, 연도별"
            rows={s.years.map((y) => ({ 연도: `${y.origin_year}년`, 행: y.rows, 논조: y.news_tone_mean_value, shap: y.news_tone_mean_shap_pp }))}
            columns={[
              { key: "연도", label: "예측 기준" },
              { key: "행", label: "행", align: "right" },
              { key: "논조", label: "평균 논조", align: "right", render: (r) => fmt.signed2(r["논조"] as number) },
              { key: "shap", label: "평균 SHAP(%p)", align: "right", render: (r) => fmt.signed2(r["shap"] as number) },
            ]}
          />
          <p className="mt-3 text-xs text-muted">{sh.limitations.join(" ")}</p>
        </Panel>
      </div>
    </section>
  );
}

/* ================= Step 7: RQ3 interaction ================= */

export function Rq3Panel() {
  const { bundle } = useWorkbench();
  const r = rq3Summary(bundle.plan_tests);
  if (!r) return null;
  const order = ["lexicon", "classifier", "llm"];
  const runs = [...r.runs].sort((a, b) => (a.role === b.role ? order.indexOf(a.measure) - order.indexOf(b.measure) || b.horizon_months - a.horizon_months : a.role === "primary" ? -1 : 1));
  const slopeRows: IntervalRow[] = r.primary.news_tone_slopes.map((s) => ({
    label: `${s.cluster_name} (${s.districts}개 구)`,
    sub: `${fmt.int(s.rows)}행 · p ${fmt.p(s.p_value)}`,
    value: s.news_tone_slope,
    ci: s.ci_95,
    tone: toneOf(s.ci_95),
  }));
  const p = r.primary;
  return (
    <section className="mt-10" aria-labelledby="rq3-title">
      <h2 id="rq3-title" className={H2}>
        구 유형 × 뉴스 상호작용 검정 <Badge tone="caution">탐색적 · 2022+ 시험을 본 뒤</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        {bundle.plan_tests?.rq3.clustering.training_end}까지로 적합한 <Term id="kmeans" /> {bundle.plan_tests?.rq3.clustering.selected_k}유형({Object.entries(r.districtsPerType).map(([n, d]) => `${n} ${d}개 구`).join(", ")})을 써서, 24개월 변동률을 뉴스 논조·유형·둘의 곱과 통제변수에 회귀하고 <Term id="interaction" /> 두 개가 함께 0인지 <Term id="wald" />을 했습니다. 표준오차는 <Term id="driscollKraay">Driscoll–Kraay</Term>(최대 시차 = 예측 기간)입니다. 직전 12개월 변동률 통제 때문에 표본은 {monthLabel(p.sample.first_month)}부터입니다.
      </p>
      <Caveat className="mt-4" tone="info" title="위 지도의 유형과 다른 유형입니다">
        이 검정의 유형은 학습 구간을 {bundle.plan_tests?.rq3.clustering.training_end}까지로 늘려 다시 적합한 것이고(유형 {r.primary.news_tone_slopes.map((x) => `${x.cluster_name} ${x.districts}개 구`).join(", ")}), 위 지도·프로파일의 유형(학습 {bundle.research.clustering.training_end_actual}까지)과 번호와 구성이 다릅니다.
      </Caveat>
      <Takeaways
        items={[
          {
            figure: `주 분석 p = ${fmt.d3(p.joint_wald.p_value)}`,
            text: `기획안의 주 분석(${p.horizon_months}개월·${MEASURE_LABELS[p.measure]})은 χ²(${p.joint_wald.df}) = ${fmt.d2(p.joint_wald.statistic)}로 ${p.joint_wald.reject_null ? "α = 0.05에서 기각됐습니다" : "기각하지 못했습니다. 구 유형별로 뉴스와 가격의 관계가 다르다는 근거가 없었습니다"}.`,
            source: "RQ3 · 결합 Wald 검정",
          },
          {
            figure: r.h6AllReject ? "6개월 민감도: 세 지수 모두 기각" : "6개월 민감도",
            text: `${r.sens.filter((x) => x.horizon_months === 6).map((x) => `${MEASURE_LABELS[x.measure]} p = ${fmt.d3(x.joint_wald.p_value)}`).join(", ")}. 24개월 민감도는 ${r.h24NoneReject ? "세 지수 모두 기각하지 못했습니다" : "일부 기각됐습니다"}. 대체로 ${r.mostNegative.cluster_name}(도심) 기울기가 가장 음수였습니다.`,
            source: "RQ3 · 민감도 분석",
          },
          {
            figure: `서울 공통 뉴스 ${fmt.share1(r.fallbackShare)}`,
            text: `표본의 ${fmt.share1(r.fallbackShare)}가 서울 전체 뉴스 값입니다. 차이가 있다면 ‘같은 서울 뉴스 흐름에 유형마다 다르게 반응했다’는 뜻일 뿐 구별 뉴스 효과가 아니며, ${r.tests}개 검정을 보정하지 않았습니다.`,
            source: "RQ3 · 표본 구성",
          },
        ]}
      />
      <Panel className="mt-6" title={`${r.tests}개 검정의 결합 Wald 결과`} description="주 분석은 강조 행입니다. 나머지는 사후에 추가한 민감도 분석이며 다중 비교를 보정하지 않았습니다.">
        <ReadingGuide
          className="mb-3"
          title="이 표 읽는 법"
          items={[
            "한 줄 = 검정 하나입니다. 색이 깔린 줄이 미리 정한 주 분석이고, 나머지는 결과를 본 뒤 추가한 민감도 분석입니다.",
            <>
              p가 0.05보다 크면 ‘기각 못 함’, 즉 유형마다 뉴스와 집값의 관계가 다르다는 근거가 없다는 뜻입니다. 검정이 여러 개라 일부는 우연히 기각될 수 있습니다(<Term id="multipleComparisons" />).
            </>,
          ]}
        />
        <DataTable
          caption="구 유형 × 뉴스 상호작용 결합 검정"
          rows={runs.map((x) => ({
            지수: `${MEASURE_LABELS[x.measure]}${x.role === "primary" ? " (주 분석)" : ""}`,
            기간: `${x.horizon_months}개월`,
            표본: `${fmt.int(x.sample.rows)} / ${x.sample.months}`,
            chi: x.joint_wald.statistic,
            p: x.joint_wald.p_value,
            reject: x.joint_wald.reject_null,
            primary: x.role === "primary",
          }))}
          columns={[
            { key: "지수", label: "뉴스 지수", className: "whitespace-nowrap" },
            { key: "기간", label: "예측 기간", className: "whitespace-nowrap" },
            { key: "표본", label: "표본 (행 / 월)", align: "right" },
            { key: "chi", label: "Wald χ²(2)", align: "right", render: (x) => fmt.d2(x["chi"] as number) },
            { key: "p", label: "p", align: "right", render: (x) => fmt.d3(x["p"] as number) },
            { key: "reject", label: "α = 0.05", render: (x) => <Badge tone={x["reject"] ? "caution" : "neutral"}>{x["reject"] ? "기각" : "기각 못 함"}</Badge> },
          ]}
          highlight={(x) => x["primary"] === true}
        />
        <p className="mt-3 text-xs text-muted">정규·χ² 근사 추론을 씁니다. 표본은 전체 25개 구 중 직전 12개월 변동률을 계산할 수 있는 구·월입니다.</p>
      </Panel>
      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <Panel title={`유형별 뉴스 논조 기울기 · ${MEASURE_LABELS[p.measure]} ${p.horizon_months}개월`} description="뉴스 논조가 1 오를 때의 24개월 변동률 차이(%p)와 95% 구간입니다. 0을 가로지르는 유형은 회색입니다.">
          <ReadingGuide
            className="mb-3"
            items={[
              "점 = 뉴스 논조가 1만큼 높았던 달에 그 유형의 이후 24개월 변동률이 몇 %p 달랐는지(기울기)입니다.",
              "가로선이 0을 가로지르는 유형(회색)은 관계를 0과 구별할 수 없습니다. 유형끼리 점 위치가 달라도 구간이 겹치면 ‘다르다’고 말하지 않습니다.",
            ]}
          />
          <IntervalPlot ariaLabel="유형별 뉴스 논조 기울기와 95% 구간" unit="" digits={1} negativeLabel="논조↑ 변동률↓" positiveLabel="논조↑ 변동률↑" rows={slopeRows} />
        </Panel>
        <Caveat title="이 검정으로 말할 수 없는 것" className="self-start">
          구별 기사가 부족해 {fmt.share1(r.fallbackShare)}의 구·월은 서울 전체 값을 씁니다. 같은 월의 모든 구가 같은 뉴스 값을 가지므로 구별 뉴스 효과를 식별하지 못하고, 유형 간 차이는 같은 서울 뉴스에 대한 반응 차이로만 읽을 수 있습니다. 인과 효과가 아닙니다.
        </Caveat>
      </div>
      <Disclosure title="모든 검정의 유형별 기울기 보기" className="mt-4">
        <DataTable
          caption="유형별 뉴스 논조 기울기, 모든 검정"
          rows={runs.flatMap((x) =>
            x.news_tone_slopes.map((s) => ({
              검정: `${MEASURE_LABELS[x.measure]} ${x.horizon_months}개월`,
              유형: `${s.cluster_name} (${s.districts}개 구)`,
              행: s.rows,
              기울기: s.news_tone_slope,
              구간: ciText(s.ci_95, 2),
              p: s.p_value,
            })),
          )}
          columns={[
            { key: "검정", label: "검정", className: "whitespace-nowrap" },
            { key: "유형", label: "유형", className: "whitespace-nowrap" },
            { key: "행", label: "행", align: "right" },
            { key: "기울기", label: "기울기(%p)", align: "right", render: (x) => fmt.signed2(x["기울기"] as number) },
            { key: "구간", label: "95% 구간", align: "right" },
            { key: "p", label: "p", align: "right", render: (x) => fmt.d3(x["p"] as number) },
          ]}
          maxHeight={360}
        />
      </Disclosure>
    </section>
  );
}

/* ================= Step 8: KPI backtest ================= */

export function KpiPanel() {
  const { bundle } = useWorkbench();
  const t = useChartTheme();
  const k = kpiSummary(bundle.plan_tests);
  if (!k) return null;
  const { scope, conventional: conv, primary, pooled } = k;
  const a = k.k.assumptions;
  const share = (b: number, n: number) => (100 * b) / n;
  const bars = [
    ...scope.models
      .filter((m) => ["B1"].includes(m.feature_group) || m.feature_group === "baseline")
      .map((m) => ({ label: m.feature_group === "baseline" ? m.model : `${m.feature_group} ${m.model}`, pct: share(m.buy_signals, m.n), kind: m.feature_group === "baseline" ? "base" : "model" })),
    { label: "통념 규칙 (전세가율)", pct: share(conv.buy_signals, conv.n), kind: "rule" },
  ];
  const colorFor = (r: Record<string, unknown>) => (r.kind === "rule" ? t.series[1] : r.kind === "base" ? t.neutral : t.series[0]);
  const pc = scope.primary_comparison;
  return (
    <section className="mt-10" aria-labelledby="kpi-title">
      <h2 id="kpi-title" className={H2}>
        기획안 KPI 사후 검증 <Badge tone="caution">탐색적 · KPI 미충족</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        {a.area_m2}㎡ · 자기자본 {fmt.share1(a.equity_share)} · 대출 금리 = 기준금리 + {fmt.d1(a.loan_spread_pp)}%p로 {a.months}개월 손익분기 변동률을 구하고, 실제 변동률이 그 이상이면 ‘매수 유리’로 봤습니다. 모델과 통념 규칙(전세가율이 학습 기간 중앙값 {fmt.d3(k.threshold)} 이상이면 매수)의 판단을 holdout {fmt.int(scope.district_months)}개 구·월에서 비교했습니다.
      </p>
      <div role="note" className="mt-4 rounded-2xl border-2 border-caution-line bg-caution-bg p-5 text-caution">
        <p className="text-lg font-semibold leading-snug">
          학습한 모델 {k.trainedCount}개 중 {k.nearAllBuy}개가 거의 모든 행에 ‘매수’를 냈습니다. XGBoost B1은 {fmt.int(scope.district_months)}행 중 {fmt.int(primary?.buy_signals)}행입니다.
        </p>
        <p className="mt-2 text-sm">
          {monthLabel(k.k.conventional_thresholds.holdout.train_end)}까지의 상승기로 학습한 모델의 예측 변동률이 손익분기({fmt.d2(k.breakEven)}%)보다 크게 높았기 때문입니다. 그래서 모델의 정밀도 {fmt.d3(primary?.precision)}는 매수가 실제로 유리했던 기저 비율 {fmt.d3(k.baseRate)}과 같고, 통념 규칙 대비 우위는 ‘항상 매수’와 ‘거의 매수 안 함’의 차이일 뿐입니다. 기획안의 KPI(모델 판단이 통념보다 낫다)는 판별력 있는 판단이 아니어서 성공으로 볼 수 없습니다.
        </p>
      </div>
      <div className="mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label={<>매수가 실제로 유리했던 비율 (<Term id="baseRate" />)</>} value={fmt.share1(k.baseRate)} note="기저 비율 · holdout" />
        <Stat label={<>모델 <Term id="precision" /> (XGBoost B1)</>} value={fmt.d3(primary?.precision)} note={`매수 신호 ${fmt.share1(k.primaryBuyShare)} · 기저 비율과 같음`} />
        <Stat label="통념 규칙 정밀도" value={fmt.d3(conv.precision)} note={`매수 ${conv.buy_signals}행뿐 · 재현율 ${fmt.d3(conv.recall)}`} />
        <Stat label="평균 실현 이익 차이 (모델 − 통념)" value={fmt.pp2(pc.mean_advantage_difference_pp)} note={`신뢰구간 보류 (비중첩 블록 ${pc.effective_nonoverlap_blocks}개)`} />
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <Panel>
          <ChartBlock
            title="‘매수’ 신호를 낸 비율 (%)"
            howToRead={[
              "막대 = 각 판단 방식이 holdout 구·월 가운데 ‘매수’라고 답한 비율입니다.",
              "모델 막대가 100% 끝까지 차 있으면 ‘언제나 매수’라고 답했다는 뜻입니다. 그러면 가려내는 힘이 없어 정밀도가 기저 비율과 같아집니다.",
              "통념 규칙 막대가 아주 짧으면 거의 ‘매수’를 내지 않았다는 뜻입니다. 둘 다 좋은 판단이라고 보기 어렵습니다.",
            ]}
            description={`기준: 매수가 실제로 유리했던 행은 ${fmt.share1(k.baseRate)}. 모델은 전부 ‘매수’, 통념 규칙은 거의 ‘매수’를 내지 않았습니다.`}
            footnote={`모델 ${scope.models.length}개 전체의 결과는 아래 표에 있습니다. 반복 검증 구간을 합친 ${fmt.int(pooled.district_months)}행에서도 통념 대비 차이(${fmt.pp2(pooled.primary_comparison.mean_advantage_difference_pp)})는 같은 이유로 커 보입니다.`}
            table={
              <DataTable
                caption="holdout KPI 사후 검증, 전체 모델"
                rows={[
                  ...scope.models.map((m) => ({ 방식: m.feature_group === "baseline" ? m.model : `${m.feature_group} ${m.model}`, n: m.n, buy: m.buy_signals, tp: m.true_positive, precision: m.precision, recall: m.recall, adv: m.mean_realized_advantage_pp })),
                  { 방식: "통념 규칙 (전세가율)", n: conv.n, buy: conv.buy_signals, tp: conv.true_positive, precision: conv.precision, recall: conv.recall, adv: conv.mean_realized_advantage_pp },
                ]}
                columns={[
                  { key: "방식", label: "판단 방식", className: "whitespace-nowrap" },
                  { key: "buy", label: "매수 신호", align: "right" },
                  { key: "tp", label: "맞은 매수", align: "right" },
                  { key: "precision", label: "정밀도", align: "right", render: (r) => fmt.d3(r["precision"] as number | null) },
                  { key: "recall", label: "재현율", align: "right", render: (r) => fmt.d3(r["recall"] as number | null) },
                  { key: "adv", label: "평균 실현 이익(%p)", align: "right", render: (r) => fmt.signed2(r["adv"] as number) },
                ]}
                highlight={(r) => r["방식"] === "통념 규칙 (전세가율)"}
                maxHeight={360}
              />
            }
          >
            <HBarChart data={bars} categoryKey="label" valueKey="pct" colorFor={colorFor} valueFormatter={(v) => `${v.toFixed(1)}%`} domain={[0, 100]} categoryWidth={150} ariaLabel="판단 방식별 매수 신호 비율" />
          </ChartBlock>
        </Panel>
        <Panel title="가정과 판정 규칙">
          <KeyValueList
            items={[
              ["평균 손익분기", `${fmt.d2(k.breakEven)}%`],
              ["실제 매수 유리", `${fmt.int(primary?.actual_buy)} / ${fmt.int(scope.district_months)}행`],
              ["holdout 기간", `${monthLabel(scope.first_month)}~${monthLabel(scope.last_month)} · ${scope.months}개월`],
              ["통합(반복 검증 포함)", `${fmt.int(pooled.district_months)}행 · 차이 ${fmt.pp2(pooled.primary_comparison.mean_advantage_difference_pp)}`],
              ["신뢰구간", `보류 (블록 ${pc.effective_nonoverlap_blocks}개)`],
            ]}
          />
          <p className="mt-4 text-xs text-muted">{bundle.plan_tests?.limitations.filter((l) => l.startsWith("KPI는")).join(" ")}</p>
        </Panel>
      </div>
      <Caveat className="mt-4" title="읽는 법">
        모델이 항상 ‘매수’를 내면 정밀도는 기저 비율이 되고 평균 이익도 ‘늘 매수’ 전략과 같습니다. 통념 규칙은 매수를 거의 내지 않아 정밀도는 높지만({fmt.d3(conv.precision)}) 매수가 유리한 행의 대부분을 놓칩니다. 이 비교는 투자 판단이 아니며 {a.months}개월 비중첩 블록이 부족해 불확실성을 정량화하지 못했습니다.
      </Caveat>
    </section>
  );
}

/* ================= weakness follow-up: effect bounds (Step 6) ================= */

const MEASURE_ORDER = ["사전 지수", "분류 모델 지수", "LLM 지수", "YouTube 모델 대리 지수", "YouTube LLM 지수"];

export function EffectBoundsPanel() {
  const { bundle } = useWorkbench();
  const s = effectBoundsSummary(bundle.effect_bounds, bundle);
  if (!s || !bundle.effect_bounds) return null;
  const eb = bundle.effect_bounds;
  const axis = Math.ceil(s.axisMax * 2) / 2;
  const groups = MEASURE_ORDER.map((m) => ({
    measure: m,
    rows: eb.rows
      .filter((r) => r.measure === m)
      .sort((a, b) => b.max_improvement_pp - a.max_improvement_pp),
  })).filter((g) => g.rows.length > 0);
  const isMax = (r: (typeof eb.rows)[number]) => s.newsRow === r || s.ytRow === r;
  return (
    <section className="mt-10" aria-labelledby="eb-title">
      <h2 id="eb-title" className={H2}>
        <Term id="effectBound" />: 있더라도 얼마나 클 수 있나 <Badge tone="caution">탐색적 · {eb.horizon_months}개월</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        &ldquo;이득 없음&rdquo;을 크기로 말하기 위해, 같은 모델 B0(댓글은 B1) 대비 오차 차이의 95% 블록 구간 하한을 자료와 양립하는 최대 개선 폭으로 읽었습니다. 막대가 짧을수록 효과가 있어도 작다는 뜻입니다.
      </p>
      <Takeaways
        items={[
          {
            figure: s.noNewsImprovement ? `뉴스 ${s.news.comparisons}개 비교 · 개선 확인 0개` : `뉴스 ${s.news.comparisons}개 비교`,
            text: `개선 쪽으로 구간이 0을 벗어난 비교가 ${s.news.ci_excluding_zero_below}개였고, 최대 개선 폭의 중앙값은 ${fmt.d2(s.news.median_compatible_improvement_pp)}%p였습니다.`,
            source: "효과 상한 · 뉴스 B − B0 (6개월)",
          },
          {
            figure: `최대 ${fmt.d2(s.news.largest_compatible_improvement_pp)}%p`,
            text: `가장 큰 값은 ${s.news.at.measure} ${s.news.at.model} ${s.news.at.feature_group}로, B0 MAE ${fmt.d2(s.newsRow?.reference_mae_pp)}의 ${fmt.int(s.news.largest_compatible_improvement_share * 100)}%입니다. 그만큼 좋아져도 MAE는 약 ${fmt.d1(s.maxCaseMae)}로 과거 평균(${fmt.d2(s.meanMae)})${s.maxCaseStillWorse ? "보다 나쁩니다" : "과 비슷합니다"}.`,
            source: "효과 상한 · 최대 개선 폭",
          },
          {
            figure: `댓글 Y1 최대 ${fmt.d2(s.youtube.largest_compatible_improvement_pp)}%p`,
            text: `${s.youtube.comparisons}개 비교 모두 ${fmt.d2(s.youtube.largest_compatible_improvement_pp)}%p(B1 MAE의 ${fmt.d1(s.youtube.largest_compatible_improvement_share * 100)}%) 이하입니다. 댓글 지수의 효과는 있더라도 매우 작습니다.`,
            source: "효과 상한 · Y1 − B1 (6개월)",
          },
        ]}
      />
      <Panel className="mt-6" title="비교별 자료와 양립하는 최대 개선 폭 (%p)" description={`막대 길이는 95% 구간 하한의 부호를 바꾼 값입니다. 0%p는 개선 근거가 없다는 뜻이고, 눈금은 0~${fmt.d1(axis)}%p입니다. 강조한 막대가 각 묶음의 최댓값입니다.`}>
        <ReadingGuide
          className="mb-4"
          items={[
            "막대 하나 = 비교 하나(뉴스나 댓글을 더한 모델 vs 같은 모델의 기준 변수군). 막대 길이 = 자료와 어긋나지 않는 가장 큰 개선 폭(%p)입니다.",
            "막대가 짧을수록 ‘효과가 있더라도 작다’는 뜻이고, 0%p에 가까우면 자료가 개선을 거의 허용하지 않는다는 뜻입니다. ‘악화 쪽’은 구간 전체가 오히려 더 틀리는 쪽이라는 뜻입니다.",
            "가장 낙관적으로 읽은 값이라 실제 효과는 이보다 작을 수 있습니다. 효과가 0이라는 증명(동등성 검정)은 아닙니다.",
          ]}
        />
        <div className="space-y-6">
          {groups.map((g) => (
            <div key={g.measure}>
              <h3 className="text-sm font-semibold text-ink">
                {g.measure} <span className="font-normal text-muted">· {g.rows[0].reference} 대비 {g.rows.length}개</span>
              </h3>
              <ul className="mt-2 space-y-1.5">
                {g.rows.map((r) => {
                  const w = Math.max(0, r.max_improvement_pp) / axis;
                  const worse = r.max_improvement_pp < 0;
                  return (
                    <li key={`${r.model}-${r.feature_group}`} className="grid grid-cols-[7.5rem_minmax(0,1fr)_4.75rem] items-center gap-2 text-xs sm:grid-cols-[9rem_minmax(0,1fr)_7rem]">
                      <span className={`truncate ${isMax(r) ? "font-semibold text-ink" : "text-ink-2"}`}>
                        {r.feature_group} {r.model}
                      </span>
                      <span className="relative block h-3.5 rounded-sm bg-surface-2" aria-hidden>
                        <span className={`absolute inset-y-0 left-0 rounded-sm ${isMax(r) ? "bg-accent" : "bg-line-strong"}`} style={{ width: `${Math.min(100, w * 100)}%`, minWidth: w > 0 ? 2 : 0 }} />
                      </span>
                      <span className="tnum text-right text-ink">
                        {worse ? <span className="text-danger">악화 쪽</span> : `${fmt.d2(r.max_improvement_pp)}%p`}
                        <span className="sr-only"> 구간 {ciText(r.ci_95, 2)}</span>
                      </span>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
        <Disclosure title="24개 비교의 수치 표 보기" className="mt-4">
          <DataTable
            caption="비교별 점추정, 95% 구간, 최대 개선 폭"
            rows={groups.flatMap((g) => g.rows).map((r) => ({ ...r, 비교: `${r.measure} · ${r.feature_group} ${r.model}` }))}
            columns={[
              { key: "비교", label: "비교", className: "whitespace-nowrap" },
              { key: "point_pp", label: "차이", align: "right", render: (r) => fmt.pp3(r.point_pp as number) },
              { key: "ci_95", label: "95% 구간", align: "right", render: (r) => ciText(r.ci_95 as [number, number], 2) },
              { key: "max_improvement_pp", label: "최대 개선", align: "right", render: (r) => fmt.pp2(clean(r.max_improvement_pp as number)) },
              { key: "reference_mae_pp", label: "기준 MAE", align: "right", render: (r) => fmt.d2(r.reference_mae_pp as number) },
            ]}
            maxHeight={320}
          />
        </Disclosure>
      </Panel>
      <p className="mt-3 text-xs text-muted">{eb.notice}</p>
    </section>
  );
}

/* ================= weakness follow-up: dong matching, measurement (Step 4) ================= */

export function DongMatchingMeasurePanel() {
  const { bundle } = useWorkbench();
  const s = dongMatchingSummary(bundle.dong_matching, bundle);
  const dm = bundle.dong_matching;
  if (!s || !dm) return null;
  const pct = (v: number) => `${(100 * v).toFixed(1)}%`;
  return (
    <section className="mt-10" aria-labelledby="dong-title">
      <h2 id="dong-title" className={H2}>
        측정 개선: <Term id="dongMatching">동 이름으로 구 찾기</Term> <Badge tone="caution">탐색적</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        제목에 구 이름이 없어도 법정동 이름(예: 목동, 대치동)이 나오면 그 구의 기사로 셌습니다. 사전은 2014년 이후 국토부 거래 원본의 법정동 이름 중 한 구에만 속하는 {s.dictNames}개이고, 두 구 이상에 나오는 {s.dictAmbiguous}개(길동·봉천동·신정동 등)는 뺐습니다.
      </p>
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <Stat label="서울 값 대체 비율" value={`${pct(s.fallbackBefore)} → ${pct(s.fallbackAfter)}`} note={`구별 값이 있는 구·월 ${fmt.int(s.districtRowsBefore)}행 → ${fmt.int(s.districtRowsAfter)}행 (전체 ${fmt.int(dm.seoul_fallback_share.rows)}행)`} />
        <Stat label="구가 배정된 기사" value={`${fmt.int(s.articlesBefore)} → ${fmt.int(s.articlesAfter)}건`} note={`전체 ${fmt.int(dm.match.articles)}건 중 · 동 이름만으로 ${fmt.int(dm.match.gained_district)}건 추가`} />
        <Stat label="오매칭 점검 (무작위 30건)" value={`${s.fpCount} / ${s.fpSample}건`} note={`${dm.false_positive_review.false_positive_names.join("·")} 등 · 단일 검토자, 블라인드 아님`} />
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel title="가장 많이 잡힌 동 이름" description="동 이름 때문에 구가 새로 배정된 기사 수 상위 10개입니다.">
          <ul className="space-y-1.5 text-sm">
            {dm.match.top_dongs.slice(0, 10).map((d) => (
              <li key={d.dong} className="flex items-center justify-between gap-3">
                <span className={s.droppedNames.includes(d.dong) ? "font-semibold text-caution" : "text-ink-2"}>
                  {d.dong}
                  {s.droppedNames.includes(d.dong) && <span className="ml-2 text-xs font-normal">오매칭 다수</span>}
                </span>
                <span className="tnum text-ink">{fmt.int(d.articles)}건</span>
              </li>
            ))}
          </ul>
        </Panel>
        <div className="space-y-3">
          <Caveat title="대부분 오매칭인 이름도 규칙대로 남겼습니다">
            {s.droppedNames.join("·")}은 중동 지역·합동 훈련·인명(정동영)처럼 장소가 아닌 뜻으로 자주 쓰여, 이 이름이 든 기사 약 {fmt.int(s.droppedArticles)}건은 대부분 오매칭입니다(정동길·정동극장 같은 실제 지명도 일부 포함). 사전 설정에 따라 그대로 두었고, 뺀 사후 진단에서는 서울 값 대체 비율이 {pct(s.fallbackWithoutDropped)}였습니다.
          </Caveat>
          <Caveat tone="info" title="여전히 대부분 서울 값입니다">
            개선했어도 구·월의 {pct(s.fallbackAfter)}는 서울 공통 값입니다. 방향 점수는 사람 검증 전의 LLM 라벨이고, 시험 기간을 본 뒤의 분석입니다.
          </Caveat>
        </div>
      </div>
    </section>
  );
}

/* ================= weakness follow-up: dong matching, models (Step 6) ================= */

export function DongMatchingModelPanel() {
  const { bundle } = useWorkbench();
  const s = dongMatchingSummary(bundle.dong_matching, bundle);
  const dm = bundle.dong_matching;
  if (!s || !dm || !s.h6) return null;
  const h = s.h6;
  const order = (c: { model: string; feature_group: string }) => (c.feature_group === "B1" ? 0 : 10) + MODELS.indexOf(c.model);
  const rows: IntervalRow[] = [...s.vsB0].sort((a, b) => order(a) - order(b)).map((c) => ({
    label: `${c.feature_group} ${c.model}`,
    sub: `vs 같은 모델 B0 · 블록 ${c.effective_nonoverlap_blocks}개`,
    value: c.mean_error_difference_pp,
    ci: c.ci_95 ?? null,
    pending: ciPendingText(c),
    tone: toneOf(c.ci_95),
  }));
  const f = s.first;
  return (
    <section className="mt-10" aria-labelledby="dongm-title">
      <h2 id="dongm-title" className={H2}>
        동 이름 지수로 다시 본 뉴스 이득 <Badge tone="caution">탐색적 · 6개월</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        동 이름으로 구를 더 찾은 LLM 지수로 6개월 예측을 다시 평가했습니다(시험 {monthLabel(h.test_start)}–{monthLabel(h.test_end)}, {fmt.int(h.n_test)}행). 오차 차이는 같은 모델의 B − B0이며 음수면 뉴스가 도움이 된 것입니다.
      </p>
      <Takeaways
        items={[
          {
            figure: f ? `${f.model} ${f.feature_group} ${fmt.pp3(f.mean_error_difference_pp)}` : "구간이 0을 벗어난 비교 없음",
            text: f
              ? `구간 ${ciText(f.ci_95, 2)}로 처음 0을 벗어난 뉴스 이득입니다. 나머지 ${s.includingZero}개는 0을 포함했습니다.`
              : `6개 비교 모두 구간이 0을 포함했습니다.`,
            source: "동 이름 LLM 지수 · B1/B2 − B0 (6개월)",
          },
          {
            figure: f ? `그래도 MAE ${fmt.d2(s.firstMae)}` : "과거 평균과 비교",
            text: f ? `그 모델의 MAE는 과거 평균(${fmt.d2(s.meanMae)})보다 여전히 크게 나쁩니다. 보정하지 않은 여러 비교 중 하나라 쓸 만한 예측 이득이 아니라 탐색적 신호입니다.` : "",
            source: "동 이름 LLM 지수 · MAE",
          },
          {
            figure: `RQ1 ${fmt.pp2(s.rq1?.difference_pp)}`,
            text: `6개월 RQ1 구간 ${fmt.ci(s.rq1?.block_ci_95)}은 여전히 0을 포함합니다.${s.rq3 ? ` RQ3 주 분석(24개월)은 Wald p = ${fmt.d3(s.rq3.joint_wald.p_value)}로 유형별 차이의 근거가 더 약해졌습니다.` : ""}`,
            source: "동 이름 LLM 지수 · RQ1·RQ3",
          },
        ]}
      />
      <Panel className="mt-6" title="B − B0 오차 차이와 95% 블록 구간 (동 이름 LLM 지수)">
        <IntervalPlot ariaLabel="동 이름 LLM 지수, 6개월 뉴스 변수군과 B0의 오차 차이" negativeLabel="뉴스가 도움" positiveLabel="B0가 나음" digits={3} rows={rows} />
        <Disclosure title="구 이름만 쓴 지수와 MAE 비교 보기" className="mt-4">
          <DataTable
            caption="6개월 MAE: 구 이름만 쓴 LLM 지수와 동 이름 확장 LLM 지수"
            rows={[...h.news_mae].sort((a, b) => order(a) - order(b)).map((r) => ({ 설정: `${r.feature_group} ${r.model}`, 구이름: r.mae_pp_llm_gu_name, 동이름: r.mae_pp_llm_dong }))}
            columns={[
              { key: "설정", label: "설정", className: "whitespace-nowrap" },
              { key: "구이름", label: "구 이름만 MAE(%p)", align: "right", render: (r) => fmt.d3(r["구이름"] as number) },
              { key: "동이름", label: "동 이름 확장 MAE(%p)", align: "right", render: (r) => fmt.d3(r["동이름"] as number) },
            ]}
          />
        </Disclosure>
      </Panel>
      <p className="mt-3 text-xs text-muted">{dm.notice} 12·24개월은 블록 수가 적어 구간을 보류했고, 다중 비교를 보정하지 않았습니다.</p>
    </section>
  );
}

/* ---------- news-only / YouTube-only models (opinion_only.v1, appendix E) ---------- */

export function OpinionOnlyPanel() {
  const { bundle } = useWorkbench();
  const o = opinionOnlySummary(bundle.opinion_only);
  if (!o || !o.six.length) return null;
  const short = (label: string) => label.replace("YouTube", "유튜브");
  const rows: IntervalRow[] = o.six.flatMap((r) =>
    r.vsG0.map((c) => ({
      label: `${r.group === "N" ? "뉴스만" : "유튜브만"} ${c.model}`,
      sub: `${short(r.label)} · 블록 ${c.effective_nonoverlap_blocks}개`,
      value: c.mean_error_difference_pp,
      ci: c.ci_95 ?? null,
      pending: ciPendingText(c),
      tone: toneOf(c.ci_95),
    })),
  );
  const lin = o.newsVsLinearB0;
  const tree = o.newsVsTreeB0.map((c) => -c.mean_error_difference_pp);
  const n0 = o.news[0]?.h;
  return (
    <section className="mt-10" aria-labelledby="oponly-title">
      <h2 id="oponly-title" className={H2}>
        뉴스만·유튜브만 모델 <Badge tone="caution">탐색적 · 6개월</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        모든 모델에 구 더미가 들어가므로, 어느 구인지만 아는 G0을 기준으로 뉴스만(N = G0 + 뉴스 논조·기사 수)과 유튜브만(Yo = G0 + 댓글 논조·수·관측 여부) 모델을 비교했습니다.
        {n0 && ` 뉴스 시험 ${monthLabel(n0.test_start)}–${monthLabel(n0.test_end)}.`} 오차 차이는 같은 모델의 N·Yo − G0이며 음수면 N·Yo 쪽이 나은 것입니다.
      </p>
      <Takeaways
        items={[
          {
            figure: `G0·과거 평균보다 나은 경우 ${o.betterThanG0OrMean}개`,
            text: `6개월 ${o.comparisons}개 비교(− G0, − 과거 평균) 어디에서도 구간이 0보다 작지 않았습니다. 뉴스만 모델 MAE ${fmt.d2(o.newsMaeRange?.[0])}–${fmt.d2(o.newsMaeRange?.[1])}는 과거 평균(${fmt.d2(o.newsMeanMae)})과 거의 같았습니다.`,
            source: "opinion_only · N·Yo − G0, N·Yo − 과거 평균",
          },
          {
            figure: `유튜브만 ${o.ytWorse.length}곳 유의하게 악화`,
            text: `${o.ytWorse.map((w) => `${short(w.label)} ${w.c.model} ${fmt.pp2(w.c.mean_error_difference_pp)} ${ciText(w.c.ci_95, 2)}`).join(", ")}로 구간 전체가 G0보다 나쁜 쪽이었습니다. 유튜브 기간 과거 평균 MAE는 ${fmt.d2(o.ytMeanMae)}입니다.`,
            source: "opinion_only · Yo − G0 (블록 5개)",
          },
          {
            figure: "트리 B0보다 낮은 건 착시",
            text: `뉴스만 모델이 같은 트리 모델 B0보다 ${Math.round(Math.min(...tree))}~${Math.round(Math.max(...tree))}%p 낮게 나온 것은 뉴스가 좋아서가 아니라 트리 B0 자체가 2022년 이후 크게 실패했기 때문입니다(B0 MAE ${fmt.d1(o.treeB0MaeRange?.[0])}~${fmt.d1(o.treeB0MaeRange?.[1])}). 선형회귀 B0(${fmt.d2(o.linearB0Mae)})보다는 유의하게 나빴습니다(${lin.map((r) => `${short(r.label)} ${fmt.pp2(r.c?.mean_error_difference_pp)} ${ciText(r.c?.ci_95, 2)}`).join(", ")}).`,
            source: "opinion_only · N − B0",
          },
        ]}
      />
      <Panel className="mt-6" title="N·Yo − G0 오차 차이와 95% 블록 구간 (6개월)">
        <ReadingGuide
          className="mb-4"
          items={[
            <>
              0보다 왼쪽이면 뉴스·댓글만 더한 모델이 ‘어느 구인지만 아는’ G0보다 덜 틀린 것이고, 오른쪽이면 더 틀린 것입니다. 가로 막대는 <Term id="blockBootstrap" /> 95% 구간입니다.
            </>,
            <>진하게 표시한 줄은 구간 전체가 0보다 오른쪽, 즉 유의하게 나빠진 경우입니다. 왼쪽으로 구간 전체가 넘어간 줄은 없습니다.</>,
          ]}
        />
        <IntervalPlot ariaLabel="뉴스만·유튜브만 모델과 G0의 6개월 오차 차이" negativeLabel="N·Yo가 나음" positiveLabel="G0(구만)가 나음" rows={rows} />
        <Disclosure title="MAE와 과거 평균 대비 차이 표 보기" className="mt-4">
          <DataTable
            caption="6개월 MAE: N·Yo, G0, 과거 평균, N·Yo − 과거 평균"
            rows={o.six.flatMap((r) =>
              r.mae.map((m, i) => ({
                측정: short(r.label),
                모델: m.model,
                own: m.own,
                g0: m.g0,
                mean: r.meanMae,
                diff: r.vsMean[i]?.mean_error_difference_pp ?? null,
                ci: ciText(r.vsMean[i]?.ci_95, 2),
              })),
            )}
            columns={[
              { key: "측정", label: "측정", className: "whitespace-nowrap" },
              { key: "모델", label: "모델", className: "whitespace-nowrap" },
              { key: "own", label: "N·Yo MAE", align: "right", render: (r) => fmt.d2(r.own as number) },
              { key: "g0", label: "G0 MAE", align: "right", render: (r) => fmt.d2(r.g0 as number) },
              { key: "mean", label: "과거 평균 MAE", align: "right", render: (r) => fmt.d2(r.mean as number) },
              { key: "diff", label: "− 과거 평균(%p)", align: "right", render: (r) => `${fmt.pp2(r.diff as number)} ${r.ci}` },
            ]}
          />
        </Disclosure>
      </Panel>
      <p className="mt-3 text-xs text-muted">
        {o.notice} 12·24개월은 블록 수가 적어 구간을 보류했고, 점추정은 뉴스만 모델이 G0보다 모두 나빴습니다(12개월 {fmt.pp2(o.h12NewsVsG0?.[0])}~{fmt.pp2(o.h12NewsVsG0?.[1])}, 24개월 {fmt.pp2(o.h24NewsVsG0?.[0])}~{fmt.pp2(o.h24NewsVsG0?.[1])}).
      </p>
    </section>
  );
}

/* ================= BigKinds location entities, measurement (Step 4) ================= */

export function LocationMatchingMeasurePanel() {
  const { bundle } = useWorkbench();
  const s = locationMatchingSummary(bundle.location_matching, bundle);
  if (!s) return null;
  const pct = (v: number) => `${(100 * v).toFixed(1)}%`;
  const bars = [
    { label: "제목 구 이름만", share: s.fallbackTitleGu },
    { label: "+ 법정동 이름", share: s.fallbackBefore },
    { label: "+ 위치 개체명", share: s.fallbackAfter },
  ];
  return (
    <section className="mt-10" aria-labelledby="loc-title">
      <h2 id="loc-title" className={H2}>
        측정 개선: <Term id="locationEntity">빅카인즈 위치 개체명</Term>으로 구 찾기 <Badge tone="caution">탐색적</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        같은 검색식·기간 54개를 로그인한 공식 화면에서 다시 내려받아 기사 식별자와 위치(장소 개체명) 열만 남기고 본문·기자·URL 등은 즉시 삭제했습니다. 위치 개체명에 서울 자치구 정식 이름이나 법정동 이름이 있으면 그 구의 기사로 셌습니다(주 규칙).
      </p>
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <Stat label="서울 값 대체 비율" value={`${pct(s.fallbackBefore)} → ${pct(s.fallbackAfter)}`} note={`구·월 ${fmt.int(s.rows)}행 중 ${fmt.int(s.fallbackRowsAfter)}행만 서울 공통 값`} />
        <Stat label="구가 배정된 기사" value={`${fmt.int(s.articlesBefore)} → ${fmt.int(s.articlesAfter)}건`} note={`전체 ${fmt.int(s.articles)}건 중 · 위치 개체명으로만 ${fmt.int(s.locationOnly)}건 추가`} />
        <Stat label="오배정 점검 (무작위 30건)" value={`명백한 오배정 ${s.fpCount}건`} note={`애매 ${s.fpUncertain}건 · 서울 지명이지만 주 대상은 다른 곳 ${s.fpElsewhere}건 (${s.fpSample}건 중, 단독 검토자)`} />
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel title="서울 값 대체 비율, 규칙을 더할 때마다" description="구·월 중 구별 기사가 10건 미만이라 서울 공통 값을 쓴 비율입니다.">
          <ul className="space-y-3 text-sm" aria-label="서울 값 대체 비율 막대">
            {bars.map((b) => (
              <li key={b.label}>
                <div className="flex items-baseline justify-between gap-3">
                  <span className="text-ink-2">{b.label}</span>
                  <span className="tnum font-semibold text-ink">{pct(b.share)}</span>
                </div>
                <div className="mt-1 h-2 overflow-hidden rounded-sm bg-surface-2" role="presentation">
                  <div className="h-full rounded-sm bg-accent" style={{ width: `${Math.max(b.share * 100, 0.6)}%` }} />
                </div>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-xs text-muted">
            약칭(예: ‘강남’)까지 인정하는 보조 규칙에서는 {pct(s.fallbackSecondary)}이고 구가 배정된 기사는 {fmt.int(s.articlesSecondary)}건입니다.
          </p>
        </Panel>
        <div className="space-y-3">
          <Caveat title="구별 측정 한계가 사실상 해소됐지만 배정이 정확하다는 뜻은 아닙니다">
            위치 개체명은 빅카인즈가 본문에서 자동 추출한 값이라, 기사 주제가 그 구가 아니어도 기자회견 장소·비교 지역처럼 본문에 나온 장소면 배정됩니다. 정확도는 30건 단일 검토자 점검뿐입니다.
          </Caveat>
          <Caveat tone="info" title="다른 지역과 이름이 겹치는 경우">
            {s.soleEntity.map(([name, n]) => `${name} ${fmt.int(n)}건`).join(" · ")}은 그 이름만으로 새로 배정된 기사 수입니다(사후 서술값). 중구·강서구는 다른 시도에도 있고, 중동은 중동 지역 뜻으로도 쓰입니다.
          </Caveat>
        </div>
      </div>
      <p className="mt-3 text-xs text-muted">{bundle.location_matching?.notice}</p>
    </section>
  );
}

/* ================= BigKinds location entities, models (Step 6) ================= */

export function LocationMatchingModelPanel() {
  const { bundle } = useWorkbench();
  const s = locationMatchingSummary(bundle.location_matching, bundle);
  const lm = bundle.location_matching;
  if (!s || !lm || !s.h6) return null;
  const h = s.h6;
  const order = (c: { model: string; feature_group: string }) => (c.feature_group === "B1" ? 0 : 10) + MODELS.indexOf(c.model);
  const toRows = (cs: typeof s.vsB0, sub: string): IntervalRow[] =>
    cs.map((c) => ({
      label: `${c.feature_group} ${c.model}`,
      sub: `${sub} · 블록 ${c.effective_nonoverlap_blocks}개`,
      value: c.mean_error_difference_pp,
      ci: c.ci_95 ?? null,
      pending: ciPendingText(c),
      tone: toneOf(c.ci_95),
    }));
  const w = s.worseVsTitle[0];
  return (
    <section className="mt-10" aria-labelledby="locm-title">
      <h2 id="locm-title" className={H2}>
        위치 개체명 지수로 다시 본 뉴스 이득 <Badge tone="caution">탐색적 · 6개월</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        구 배정을 거의 완성한 LLM 지수(서울 값 대체 {fmt.share1(s.fallbackAfter)})로 6개월 예측을 다시 평가했습니다(시험 {monthLabel(h.test_start)}–{monthLabel(h.test_end)}, {fmt.int(h.n_test)}행). 오차 차이는 같은 모델의 B − B0이며 음수면 뉴스가 도움이 된 것입니다. 기준선·S0·B0 예측은 기존 실행과 완전히 같았습니다.
      </p>
      <Takeaways
        items={[
          {
            figure: `B0 대비 ${s.includingZeroB0}/${s.vsB0.length}개가 0 포함`,
            text: `6개 비교 모두 구간이 0을 포함했습니다. 예: ${s.vsB0
              .filter((c) => c.feature_group === "B1" && c.model !== "선형회귀")
              .map((c) => `${c.model} B1 ${fmt.pp3(c.mean_error_difference_pp)} ${ciText(c.ci_95)}`)
              .join(", ")}.${s.secondaryBelow[0] ? ` 약칭까지 인정한 보조 규칙에서는 ${s.secondaryBelow[0].model} ${s.secondaryBelow[0].feature_group}만 ${fmt.pp3(s.secondaryBelow[0].mean_error_difference_pp)} ${ciText(s.secondaryBelow[0].ci_95)}로 유의했지만 보정하지 않은 여러 비교 중 하나입니다.` : ""}`,
            source: "location_matching · B1/B2 − B0 (6개월)",
          },
          {
            figure: w ? `제목만 쓴 지수보다 ${w.model} ${w.feature_group}가 나쁨` : "제목만 쓴 지수와 차이 없음",
            text: w ? `구 이름만 쓴 LLM 지수 대비로는 ${w.model} ${w.feature_group}가 ${fmt.pp3(w.mean_error_difference_pp)} ${ciText(w.ci_95)}로 오히려 유의하게 나빴고 나머지는 0을 포함했습니다. 구별 기사를 늘려도 더 나아지지 않았습니다.` : "6개 비교 모두 구간이 0을 포함했습니다.",
            source: "location_matching · 위치 지수 − 제목 지수",
          },
          {
            figure: `RQ1 ${fmt.pp2(s.rq1?.difference_pp)}`,
            text: `6개월 RQ1 구간 ${fmt.ci(s.rq1?.block_ci_95, 3)}은 상한이 0에 거의 닿았지만 0을 포함했습니다(단순 Welch p는 작지만 블록 구간으로 판정).${s.rq3 ? ` RQ3 주 분석(24개월)은 Wald p = ${fmt.d3(s.rq3.joint_wald.p_value)}로 유형별 차이의 근거가 없었습니다.` : ""}`,
            source: "location_matching · RQ1·RQ3",
          },
        ]}
      />
      <Caveat className="mt-4" tone="info" title="결론은 측정이 서울 값에 묻혀서 생긴 것이 아닙니다">
        구별 측정 한계를 해소해도 결론은 같았습니다. 뉴스 논조가 구별 집값 예측에 도움이 된다는 근거가 없다는 결론은 측정이 서울 값에 묻혀서 생긴 것이 아닙니다.
      </Caveat>
      <Panel className="mt-6" title="B − B0 오차 차이와 95% 블록 구간 (위치 개체명 LLM 지수)">
        <IntervalPlot ariaLabel="위치 개체명 LLM 지수, 6개월 뉴스 변수군과 B0의 오차 차이" negativeLabel="뉴스가 도움" positiveLabel="B0가 나음" digits={3} rows={toRows([...s.vsB0].sort((a, b) => order(a) - order(b)), "vs 같은 모델 B0")} />
        <Disclosure title="제목만 쓴 LLM 지수와 비교 보기" className="mt-4">
          <IntervalPlot ariaLabel="위치 개체명 LLM 지수와 제목만 쓴 LLM 지수의 6개월 오차 차이" negativeLabel="위치 지수가 나음" positiveLabel="제목 지수가 나음" digits={3} rows={toRows([...s.vsTitle].sort((a, b) => order(a) - order(b)), "vs 제목 구 이름만")} />
          <div className="mt-4">
          <DataTable
            caption="6개월 MAE: 제목만 쓴 LLM 지수와 위치 개체명 LLM 지수"
            rows={[...h.news_mae].sort((a, b) => order(a) - order(b)).map((r) => ({ 설정: `${r.feature_group} ${r.model}`, 제목: r.mae_pp_llm_title, 위치: r.mae_pp_llm_location }))}
            columns={[
              { key: "설정", label: "설정", className: "whitespace-nowrap" },
              { key: "제목", label: "제목만 MAE(%p)", align: "right", render: (r) => fmt.d3(r["제목"] as number) },
              { key: "위치", label: "위치 개체명 MAE(%p)", align: "right", render: (r) => fmt.d3(r["위치"] as number) },
            ]}
          />
          </div>
        </Disclosure>
      </Panel>
      <p className="mt-3 text-xs text-muted">{lm.notice} 12·24개월은 블록 수가 적어 구간을 보류했습니다. 과거 평균 MAE는 {fmt.d2(s.meanMae)}입니다.</p>
    </section>
  );
}

/* ================= LLM-free SO-PMI lexicon, measurement (Step 4) ================= */

export function SopmiMeasurePanel() {
  const { bundle } = useWorkbench();
  const s = sopmiSummary(bundle.sopmi);
  const sp = bundle.sopmi;
  if (!s || !sp) return null;
  const total = s.positiveArticles + s.negativeArticles + s.neutralArticles;
  const segs = [
    { label: "긍정(낙관)", n: s.positiveArticles, cls: "bg-accent" },
    { label: "중립", n: s.neutralArticles, cls: "bg-line-strong" },
    { label: "부정(비관)", n: s.negativeArticles, cls: "bg-caution" },
  ];
  const WordList = ({ title, words, flagged }: { title: string; words: { word: string; so: number }[]; flagged?: string[] }) => (
    <div>
      <p className="text-xs font-semibold text-ink">{title}</p>
      <ul className="mt-1.5 flex flex-wrap gap-1.5">
        {words.map((w) => (
          <li key={w.word} className={`rounded-sm border px-2 py-0.5 text-xs ${flagged?.includes(w.word) ? "border-caution-line bg-caution-bg text-caution" : "border-line bg-surface-2 text-ink-2"}`}>
            {w.word} <span className="tnum text-muted">{fmt.d1(w.so)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
  return (
    <section className="mt-10" aria-labelledby="sopmi-title">
      <h2 id="sopmi-title" className={H2}>
        LLM 없이 자동 구축한 감성 사전 (<Term id="sopmi" />) <Badge tone="caution">탐색적 · 작동하지 않음</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        LLM이나 외부 모델 없이, 2014~2021년 제목 {fmt.int(s.trainingTitles)}건에서 형태소 분석과 씨앗 단어(긍정 {sp.seeds.positive.length}개·부정 {sp.seeds.negative.length}개)의 공출현으로 긍정 {s.posWords}개·부정 {s.negWords}개 단어 사전을 자동으로 만들었습니다.
      </p>
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <Stat label="점수가 붙은 기사의 쏠림" value={`긍정 ${fmt.int(s.positiveArticles)} : 부정 ${fmt.int(s.negativeArticles)}`} note={`점수가 0이 아닌 기사 ${fmt.share1(s.nonzeroShare)}`} />
        <Stat label="서울 월 지수가 양수인 달" value={`${s.seoulPositiveMonths} / ${s.seoulMonths}개월`} note="음의 달이 없어 RQ1을 계산할 수 없었습니다" />
        <Stat label="LLM 라벨과의 일치 (κ)" value={fmt.d3(s.kappa)} note={`일치율 ${fmt.d3(s.agreement)} · 구·월 지수 Spearman ${fmt.d3(s.spearmanDistrictMonth)} (LLM 라벨도 참값은 아님)`} />
      </div>
      <Panel className="mt-6" title="기사 점수의 방향 분포" description="사전 점수의 부호로 나눈 기사 수입니다. 모든 기사가 같은 방향으로 쏠려 있으면 방향을 가려내는 측정이 아닙니다.">
        <div className="flex h-3 overflow-hidden rounded-sm" role="img" aria-label={segs.map((g) => `${g.label} ${fmt.int(g.n)}건`).join(", ")}>
          {segs.map((g) => (
            <div key={g.label} className={g.cls} style={{ width: `${(100 * g.n) / total}%` }} />
          ))}
        </div>
        <ul className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-ink-2">
          {segs.map((g) => (
            <li key={g.label} className="flex items-center gap-1.5">
              <span className={`inline-block size-2.5 rounded-sm ${g.cls}`} aria-hidden />
              {g.label} <span className="tnum font-semibold text-ink">{fmt.int(g.n)}건 ({fmt.share1(g.n / total)})</span>
            </li>
          ))}
        </ul>
      </Panel>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel title="사전 상위 단어" description="숫자는 SO 점수(클수록 씨앗 긍정 단어와, 작을수록 부정 단어와 함께 나옴)입니다. 일반어는 붉게 표시했습니다.">
          <div className="space-y-4">
            <WordList title="긍정 쪽 상위" words={s.topPositive} flagged={s.genericInPositive} />
            <WordList title="부정 쪽 상위" words={s.topNegative} />
          </div>
          <p className="mt-3 text-xs text-muted">부정 쪽 상위어는 그럴듯했지만, 긍정 사전에는 {s.genericInPositive.join("·")} 같은 일반어가 들어갔습니다.</p>
        </Panel>
        <div className="space-y-3">
          <Caveat title="왜 한쪽으로 쏠렸나">
            공출현 횟수에만 +1 평활을 하자, 드문 부정 씨앗과 한 번도 같이 나오지 않은 드물거나 중간 빈도의 단어가 양의 PMI를 얻어 후보 대부분이 부정 쪽으로 밀렸습니다. 그 부풀림을 피한 {s.genericInPositive.join("·")} 같은 일반어가 긍정 사전에 들어갔고 대부분의 제목 점수가 양수가 됐습니다.
          </Caveat>
          <Caveat tone="info" title="결과를 본 뒤 고치지 않았습니다">
            사전을 결과를 본 뒤 고치면 결과에 맞춘 조정이 되므로 고치지 않고 그대로 보고합니다. 측정 품질 면에서는 LLM 라벨이나 사람이 만든 사전이 나았습니다.
          </Caveat>
        </div>
      </div>
      <p className="mt-3 text-xs text-muted">{sp.notice}</p>
    </section>
  );
}

/* ================= LLM-free SO-PMI lexicon, models (Step 6) ================= */

export function SopmiModelPanel() {
  const { bundle } = useWorkbench();
  const s = sopmiSummary(bundle.sopmi);
  const sp = bundle.sopmi;
  if (!s || !sp || !s.h6) return null;
  const toRows = (cs: typeof s.vsB0, sub: string): IntervalRow[] =>
    cs.map((c) => ({
      label: `${c.feature_group} ${c.model}`,
      sub: `${sub} · 블록 ${c.effective_nonoverlap_blocks}개`,
      value: c.mean_error_difference_pp,
      ci: c.ci_95 ?? null,
      pending: ciPendingText(c),
      tone: toneOf(c.ci_95),
    }));
  const imp = s.improves[0];
  const wor = s.worsens[0];
  return (
    <section className="mt-10" aria-labelledby="sopmim-title">
      <h2 id="sopmim-title" className={H2}>
        자동 사전 지수로 본 뉴스 이득 <Badge tone="caution">탐색적 · 6개월</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        측정이 작동하지 않았다는 점을 전제로, 자동 사전 지수를 같은 방식으로 6개월 예측에 넣어 봤습니다. 오차 차이는 같은 모델의 B − B0이며 음수면 뉴스가 도움이 된 것입니다. 서울 월 지수가 모두 양수라 RQ1은 계산하지 못했습니다.
      </p>
      <Takeaways
        items={[
          {
            figure: "방향이 서로 반대",
            text: `${imp ? `${imp.model} ${imp.feature_group} ${fmt.pp3(imp.mean_error_difference_pp)} ${ciText(imp.ci_95)}는 개선이지만, ` : ""}${wor ? `${wor.model} ${wor.feature_group} ${fmt.pp3(wor.mean_error_difference_pp)} ${ciText(wor.ci_95)}는 악화였습니다. ` : ""}나머지 ${s.includingZero}개는 0을 포함했습니다.`,
            source: "sopmi · B1/B2 − B0 (6개월)",
          },
          {
            figure: `LLM 지수 대비 ${s.llmIncludingZero}/${s.vsLlm.length}개가 0 포함`,
            text: "같은 변수군의 LLM 지수와 비교하면 6개 모두 구간이 0을 포함해, 자동 사전이 LLM 지수보다 낫거나 못하다고 말할 근거가 없었습니다.",
            source: "sopmi · 자동 사전 − LLM 지수",
          },
          {
            figure: "쓸 만한 측정이 아니었음",
            text: `점수가 한쪽으로 쏠리고(κ ${fmt.d3(s.kappa)}) RQ1도 계산하지 못했으므로, 이 비교의 방향이 엇갈린 것을 뉴스 효과로 읽을 수 없습니다.`,
            source: "sopmi · 측정 진단",
          },
        ]}
      />
      <Panel className="mt-6" title="B − B0 오차 차이와 95% 블록 구간 (자동 사전 지수)">
        <IntervalPlot ariaLabel="자동 사전 지수, 6개월 뉴스 변수군과 B0의 오차 차이" negativeLabel="뉴스가 도움" positiveLabel="B0가 나음" digits={3} rows={toRows(s.vsB0, "vs 같은 모델 B0")} />
        <Disclosure title="LLM 지수와 비교 보기" className="mt-4">
          <IntervalPlot ariaLabel="자동 사전 지수와 LLM 지수의 6개월 오차 차이" negativeLabel="자동 사전이 나음" positiveLabel="LLM 지수가 나음" digits={3} rows={toRows(s.vsLlm, "vs LLM 지수")} />
          <div className="mt-4">
          <DataTable
            caption="6개월 MAE: LLM 지수와 자동 사전 지수"
            rows={s.h6.news_mae.map((r) => ({ 설정: `${r.feature_group} ${r.model}`, llm: r.mae_pp_llm, sopmi: r.mae_pp_sopmi }))}
            columns={[
              { key: "설정", label: "설정", className: "whitespace-nowrap" },
              { key: "llm", label: "LLM 지수 MAE(%p)", align: "right", render: (r) => fmt.d3(r.llm as number) },
              { key: "sopmi", label: "자동 사전 MAE(%p)", align: "right", render: (r) => fmt.d3(r.sopmi as number) },
            ]}
          />
          </div>
        </Disclosure>
      </Panel>
      <p className="mt-3 text-xs text-muted">{sp.notice} 12·24개월은 블록 수가 적어 구간을 보류했고, 사전을 결과를 본 뒤 고치지 않았으며, 다중 비교를 보정하지 않았습니다.</p>
    </section>
  );
}

/* ================= Appendix H (literature-based additions) ================= */

const H_MEASURES: Record<string, string> = { news_lexicon: "사전 지수", news_classifier: "분류 모델 지수", news_llm: "LLM 지수", news_location: "위치 개체명 LLM 지수" };
const range2 = (r: [number, number] | null | undefined) => (r ? `${r[0].toFixed(2)}~${r[1].toFixed(2)}` : "—");
const sigP = (p: number | null | undefined, note?: string) => {
  const hit = typeof p === "number" && p < 0.05;
  return (
    <span className={hit ? "font-semibold text-ink" : "text-ink-2"}>
      {fmt.p(p)}
      {hit && note ? <span className="ml-1 text-2xs font-normal text-caution">{note}</span> : null}
    </span>
  );
};

/* ---------- Step 5: Seoul monthly VAR / Granger / local projections ---------- */

export function SeoulTimeSeriesPanel() {
  const { bundle } = useWorkbench();
  const t = useChartTheme();
  const s = seoulTimeSeriesSummary(bundle.appendix_h_ts);
  if (!s) return null;
  const pathData = Array.from({ length: 12 }, (_, i) => {
    const h = i + 1;
    const at = (p: TsPeriod, m: TsMeasure) => s.get(p, m).lpTone.path.find((x) => x.h === h)?.coef_pp ?? null;
    return { h: String(h), preLlm: at("pre_test_2014_2021", "llm"), preLoc: at("pre_test_2014_2021", "location"), fullLlm: at("full", "llm"), fullLoc: at("full", "location") };
  });
  const peakRows: IntervalRow[] = s.cells.map((c) => ({
    label: `${TS_PERIOD_LABELS[c.period]} · ${c.measure === "llm" ? "제목 지수" : "위치 지수"}`,
    sub: `최대 반응 ${c.lpTone.peak_abs.h}개월 뒤 · VAR 관측 ${c.observations}개월`,
    value: c.lpTone.peak_abs.coef_pp,
    ci: c.lpTone.peak_abs.ci_95,
    tone: c.period === "full" ? "worse" : "emphasis",
  }));
  const gRows = s.cells.map((c) => ({
    구분: `${TS_PERIOD_LABELS[c.period]} · ${c.measure === "llm" ? "제목 지수" : "위치 지수"}`,
    a: c.toneToPrice.p_value,
    b: c.countToPrice.p_value,
    c: c.priceToTone.p_value,
    d: c.priceToCount.p_value,
  }));
  const pre = s.get("pre_test_2014_2021", "llm");
  const preLoc = s.get("pre_test_2014_2021", "location");
  return (
    <section className="mt-10" aria-labelledby="ts-title">
      <h2 id="ts-title" className={H2}>
        서울 월 단위 시계열: 표본 안에서는 뉴스가 앞섰나 <Badge tone="caution">탐색적 · 표본 내</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        해외 문헌(<Term id="granger">그레인저 인과</Term>를 쓴 연구 등)처럼 서울 전체를 월 하나의 점으로 놓고 집값 변동률·뉴스 논조·기사 수를 <Term id="var">VAR</Term>로 묶었습니다. 표본 안에서 설명되는 관계이며 시험 기간 예측과는 다른 질문입니다.
      </p>
      <Takeaways
        items={[
          {
            figure: `2022년 이전 p = ${fmt.d3(pre.toneToPrice.p_value)} · ${fmt.d3(preLoc.toneToPrice.p_value)}`,
            text: `${pre.start}~${pre.end}에는 뉴스 논조가 집값을 그레인저 인과하는 결과가 나왔습니다(제목 지수 · 위치 지수). 기사 수는 제목 지수 모형에서 집값과 양방향 모두 유의했고, 위치 지수 모형에서는 기사 수 → 집값만 유의했습니다.`,
            source: "appendix_h_ts · VAR 그레인저 F 검정",
          },
          {
            figure: `전체 기간 p ${range2(s.fullToneCountPRange)}`,
            text: `전체 기간(~${s.get("full", "llm").end})으로 넓히면 논조·기사 수 모두 집값을 앞서지 못했습니다(유의하지 않음).`,
            source: "appendix_h_ts · 전체 기간 VAR",
          },
          {
            figure: "3개월 뒤 반응: 유의 → 유의하지 않음",
            text: `논조 1 SD 충격 3개월 뒤 반응은 2022년 이전 ${fmt.pp2(s.preAt3?.[0])}~${fmt.pp2(s.preAt3?.[1])}로 ${s.preAt3Significant ? "유의했지만" : "유의하지 않았고"}, 전체 기간의 같은 시차 반응은 ${fmt.pp2(s.fullAt3?.[0])}·${fmt.pp2(s.fullAt3?.[1])}로 ${s.fullAt3Zero ? "유의하지 않았습니다" : "일부 유의했습니다"}. 전체 기간의 최대 반응(${fmt.pp2(s.fullPeak?.[0])}~${fmt.pp2(s.fullPeak?.[1])})은 다른 시점에 나타납니다.`,
            source: "appendix_h_ts · 국소 투영",
          },
        ]}
      />
      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        <Panel title="그레인저 인과 p값 (VAR 시차 AIC)" description={`p < 0.05는 굵게 표시합니다. VAR 시차 ${s.cells[0].lags}, 관측 ${s.cells[0].observations}개월(2022년 이전)·${s.cells[2].observations}개월(전체).`}>
          <ReadingGuide
            className="mb-3"
            items={[
              "‘뉴스 → 집값’ 열은 뉴스의 과거 값이 집값 변동률의 미래를 예측하는 데 도움이 되는지의 p값입니다. 작을수록 도움이 된다는 뜻입니다.",
              "‘집값 → 뉴스’ 열이 함께 작으면 뉴스가 집값을 앞선 것이 아니라 서로 따라간 것일 수 있습니다.",
            ]}
          />
          <DataTable
            caption="그레인저 인과 검정 p값"
            rows={gRows}
            columns={[
              { key: "구분", label: "기간 · 측정", className: "whitespace-nowrap" },
              { key: "a", label: "논조→집값", align: "right", render: (r) => sigP(r.a) },
              { key: "b", label: "기사수→집값", align: "right", render: (r) => sigP(r.b) },
              { key: "c", label: "집값→논조", align: "right", render: (r) => sigP(r.c) },
              { key: "d", label: "집값→기사수", align: "right", render: (r) => sigP(r.d) },
            ]}
          />
        </Panel>
        <Panel title="논조 충격 뒤 집값 변동률 반응" description="논조가 1 SD 높아진 뒤 시차별 월 변동률 반응(%p)입니다. 선은 12개월까지의 경로입니다.">
          <ChartBlock
            title={<><Term id="localProjection" /> 반응 경로</>}
            howToRead={["선이 0 위면 논조가 평소보다 낙관적일 때 집값이 더 올랐다는 뜻입니다. 실선(2022년 이전)은 3개월 뒤 크게 내려가고, 점선(전체)은 같은 시점에 0 근처이며 최대 반응은 다른 시점에 나타납니다."]}
            legend={
              <Legend
                items={[
                  { label: "2022년 이전 · 제목", color: t.series[0], kind: "line" },
                  { label: "2022년 이전 · 위치", color: t.series[2], kind: "line" },
                  { label: "전체 · 제목", color: t.series[1], kind: "dash" },
                  { label: "전체 · 위치", color: t.series[4], kind: "dash" },
                ]}
              />
            }
          >
            <TimeSeriesChart
              data={pathData}
              xKey="h"
              xFormatter={(v) => `${v}개월`}
              series={[
                { key: "preLlm", label: "2022년 이전 · 제목", color: t.series[0] },
                { key: "preLoc", label: "2022년 이전 · 위치", color: t.series[2] },
                { key: "fullLlm", label: "전체 · 제목", color: t.series[1], dash: true },
                { key: "fullLoc", label: "전체 · 위치", color: t.series[4], dash: true },
              ]}
              yUnit="%p"
              refY={0}
              height={250}
              yTickFormatter={(v) => v.toFixed(1)}
              ariaLabel="논조 충격 후 집값 변동률 국소 투영 반응, 2022년 이전과 전체 기간"
            />
          </ChartBlock>
        </Panel>
      </div>
      <Panel className="mt-6" title="최대 반응과 95% 구간 (Newey–West)" description="시차 1~12개월 중 절댓값이 가장 큰 반응입니다. 시차를 고르면 다중 비교가 생겨 구간이 좁게 읽힐 수 있습니다.">
        <IntervalPlot ariaLabel="논조 충격의 최대 반응과 95% 구간, 기간별" negativeLabel="집값 변동률 낮아짐" positiveLabel="집값 변동률 높아짐" rows={peakRows} />
        <p className="mt-3 text-sm text-ink-2">
          같은 3개월 뒤로 맞춰 보면 2022년 이전은 {s.cells.filter((c) => c.period !== "full").map((c) => `${fmt.pp2(c.lpAt3.coef_pp)} ${fmt.ci(c.lpAt3.ci_95)}`).join(", ")}, 전체 기간은 {s.cells.filter((c) => c.period === "full").map((c) => `${fmt.pp2(c.lpAt3.coef_pp)} ${fmt.ci(c.lpAt3.ci_95)}`).join(", ")}로 {s.fullAt3Zero ? "구간이 0을 포함합니다" : "일부는 0을 포함하지 않습니다"}.
        </p>
      </Panel>
      <Caveat className="mt-4" tone="info" title="표본 안의 관계는 2022년 이후 이어지지 않았고 예측 이득으로도 이어지지 않았습니다">
        해외 문헌처럼 표본 내에서는 뉴스가 집값을 앞서는 관계가 보이지만, 그 관계는 2022년 이후 유지되지 않았고 표본 외 예측 이득으로 이어지지 않았습니다(6단계). 그레인저 인과는 인과가 아닌 시간상 선행이며, 월 단위로 합친 서울 시계열이라 구별 효과를 보지 않습니다.
      </Caveat>
      <p className="mt-3 text-xs text-muted">{bundle.appendix_h_ts?.notice}</p>
    </section>
  );
}

/* ---------- Step 5: policy event study ---------- */

export function EventStudyPanel() {
  const { bundle } = useWorkbench();
  const t = useChartTheme();
  const e = eventStudySummary(bundle.appendix_h_ts);
  if (!e) return null;
  const rows: IntervalRow[] = e.rows.map((r) => ({
    label: `${EVENT_LABELS[r.direction]} ${r.events}건`,
    sub: `연도 블록 ${r.year_blocks}개 · 발표 전 ${fmt.pp2(r.pre_mean_pp)} → 후 ${fmt.pp2(r.post_mean_pp)}`,
    value: r.post_minus_pre_pp,
    ci: r.ci_95,
    pending: r.ci_95 ? null : "신뢰구간 보류",
  }));
  return (
    <section className="mt-10" aria-labelledby="ev-title">
      <h2 id="ev-title" className={H2}>
        정책 <Term id="eventStudy">사건 연구</Term>: 발표 전후 서울 변동률 <Badge tone="caution">탐색적</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        부동산 대책 {e.totalEvents}건 중 발표 전후 창(−3~+6개월)이 온전한 {e.eventsUsed}건으로, 발표 후 6개월 평균에서 발표 전 3개월 평균을 뺐습니다. 신뢰구간은 발표 연도를 통째로 다시 뽑는 블록 부트스트랩입니다.
      </p>
      <div className="mt-4 grid gap-6 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
        <Panel title="발표 후 − 발표 전 평균 변동률과 95% 구간" description="모든 구간이 0을 포함했습니다.">
          <IntervalPlot ariaLabel="정책 유형별 발표 후 6개월 − 발표 전 3개월 서울 월 변동률 차이와 95% 구간" negativeLabel="발표 후 둔화" positiveLabel="발표 후 가속" rows={rows} />
        </Panel>
        <Panel title="발표 전후 평균 경로" description="0 = 발표월. 월 변동률(%p)의 유형별 평균입니다.">
          <TimeSeriesChart
            data={e.path}
            xKey="k"
            xFormatter={(v) => (v === "0" ? "발표월" : `${v}개월`)}
            series={e.rows.map((r, i) => ({ key: r.direction, label: EVENT_LABELS[r.direction], color: t.series[i === 0 ? 0 : i === 1 ? 1 : 2] }))}
            yUnit="%p"
            refY={0}
            height={230}
            yTickFormatter={(v) => v.toFixed(1)}
            ariaLabel="정책 유형별 발표 전후 서울 월 변동률 평균 경로"
          />
        </Panel>
      </div>
      <Caveat className="mt-4" title="대책이 겹쳐 개별 효과를 떼어 볼 수 없습니다">
        {e.totalEvents}건 중 {e.overlapped}건의 창에 다른 대책이 겹치고 {e.sameDirection}건은 같은 방향의 대책이 겹칩니다. 평균 경로에는 다른 대책의 영향이 섞이며, 사건이 독립이 아닙니다. 완화(+) 쪽이 커 보여도 구간은 0을 포함합니다.
      </Caveat>
    </section>
  );
}

/* ---------- Step 6: formal predictive-accuracy tests ---------- */

export function FormalTestsPanel() {
  const { bundle } = useWorkbench();
  const f = formalTestsSummary(bundle.appendix_h_core);
  if (!f) return null;
  const against = f.dmAbsAgainstNews[0];
  const pair = (a: number, b: number) => `${a} / ${b}`;
  const six = f.six.map((x) => ({
    측정: H_MEASURES[x.measure] ?? x.measure,
    설정: `${x.group} ${x.model}`,
    sq: x.dm_squared,
    ab: x.dm_absolute,
    cw: x.cw_squared,
  }));
  return (
    <section className="mt-10" aria-labelledby="ft-title">
      <h2 id="ft-title" className={H2}>
        정식 예측력 검정: <Term id="dieboldMariano">DM</Term>과 <Term id="clarkWest">Clark–West</Term> <Badge tone="caution">탐색적</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        뉴스 변수군(B1·B2)과 같은 모델 B0의 비교 {f.all.tests}쌍(측정 4 × 변수군 2 × 모델 3 × 예측 기간 3)을 저장된 시험 예측에 적용했습니다. 월별 구 평균 오차 차이를 쓰며 Newey–West 분산과 소표본 보정(HLN)을 썼습니다.
      </p>
      <Takeaways
        items={[
          {
            figure: `DM ${f.h6.dmSqNews}/${f.h6.tests}`,
            text: `6개월 제곱오차 기준으로 뉴스가 유의하게 나은 경우는 ${f.h6.dmSqNews}/${f.h6.tests}입니다. 절대오차 기준의 유일한 기각(${f.h6.dmAbsRef}/${f.h6.tests})은 ${against ? `${H_MEASURES[against.measure]} ${against.group} ${against.model}로 ` : ""}뉴스가 더 나쁜 쪽이었습니다.`,
            source: "appendix_h_core · DM(HLN) 양측 5%",
          },
          {
            figure: `CW ${f.h6.cw}/${f.h6.tests} · ${f.all.cw}/${f.all.tests}`,
            text: `중첩 모델용 Clark–West는 6개월 ${f.h6.cw}/${f.h6.tests}, 전체 ${f.all.cw}/${f.all.tests}를 기각했습니다. 하지만 이는 ‘뉴스 계수가 0이 아닐 수 있다’는 뜻이지 실제 오차가 줄었다는 뜻이 아닙니다.`,
            source: "appendix_h_core · Clark–West 단측 5%",
          },
          {
            figure: `기각의 ${f.h24.cw}/${f.all.cw}가 24개월`,
            text: `기각 대부분은 비중첩 블록이 1개뿐이고 HAC 추정이 불안정한 24개월에서 나왔습니다. 12·24개월 DM에서 뉴스가 나은 경우는 제곱오차 ${f.longDmSq}/${f.longTests}, 절대오차 ${f.longDmAbs}/${f.longTests}이었습니다. 유튜브 Y1은 B1보다 나은 경우가 ${f.y1?.favorsY1 ?? 0}건이고 제곱오차 ${f.y1?.worseSq ?? 0}/${f.y1?.tests ?? 12}는 오히려 유의하게 나빴습니다.`,
            source: "appendix_h_core · 예측 기간별 집계",
          },
        ]}
      />
      <Panel className="mt-6" title="예측 기간별 기각 수" description="‘뉴스 / 기준’은 뉴스 모델이 유의하게 나은 수 / B0가 유의하게 나은 수입니다(양측 5%).">
        <ReadingGuide
          className="mb-3"
          items={[
            "DM은 ‘두 모델의 오차가 같다’를 검정합니다. 뉴스가 나은 쪽으로 기각돼야 ‘오차를 줄였다’고 말할 수 있습니다.",
            "Clark–West는 ‘뉴스 변수에 예측 정보가 있을 수 있다’를 봅니다. 큰 모델이 추정 잡음 때문에 불리해지는 것을 보정한 단측 검정이라 DM보다 쉽게 기각됩니다.",
          ]}
        />
        <DataTable
          caption="DM과 Clark–West 기각 수, 예측 기간별"
          rows={f.rows}
          highlight={(r) => r.key === "all"}
          columns={[
            { key: "label", label: "예측 기간", className: "whitespace-nowrap font-semibold" },
            { key: "tests", label: "비교 수", align: "right" },
            { key: "dmSq", label: "DM 제곱오차 (뉴스 / 기준)", align: "right", render: (r) => pair(r.dmSqNews, r.dmSqRef) },
            { key: "dmAbs", label: "DM 절대오차 (뉴스 / 기준)", align: "right", render: (r) => pair(r.dmAbsNews, r.dmAbsRef) },
            { key: "cw", label: "Clark–West 기각", align: "right", render: (r) => `${r.cw} / ${r.tests}` },
          ]}
        />
        <p className="mt-4">
          <span className="seal-inline text-base!">판정: DM으로도 뉴스의 오차 감소 근거 없음</span>
        </p>
      </Panel>
      <Caveat className="mt-4" tone="info" title="Clark–West 기각을 ‘뉴스가 도움이 된다’로 읽지 마세요">
        Clark–West는 제곱오차에만 정의되고 ‘추가한 변수가 예측 정보를 가질 수 있는가’를 묻습니다. 6개월에서 일부 기각돼도 같은 비교의 DM은 기각되지 않았습니다. 24개월은 비중첩 블록이 1개뿐이라 이 검정들의 추정이 불안정합니다.
      </Caveat>
      <Disclosure title="6개월 24개 비교의 p값 전체 보기" className="mt-4">
        <DataTable
          caption="6개월 뉴스 변수군 − B0 비교의 DM·Clark–West p값"
          rows={six}
          maxHeight={420}
          columns={[
            { key: "측정", label: "뉴스 측정", className: "whitespace-nowrap" },
            { key: "설정", label: "설정", className: "whitespace-nowrap" },
            { key: "sq", label: "DM 제곱 p", align: "right", render: (r) => sigP(r.sq.p_value, (r.sq.statistic ?? 0) > 0 ? "뉴스 나쁨" : "뉴스 나음") },
            { key: "ab", label: "DM 절대 p", align: "right", render: (r) => sigP(r.ab.p_value, (r.ab.statistic ?? 0) > 0 ? "뉴스 나쁨" : "뉴스 나음") },
            { key: "cw", label: "Clark–West p", align: "right", render: (r) => sigP(r.cw.p_value, "기각") },
          ]}
        />
      </Disclosure>
      <p className="mt-3 text-xs text-muted">{f.notice}</p>
    </section>
  );
}

/* ---------- Step 6: direction hit rates ---------- */

export function DirectionPanel() {
  const { bundle } = useWorkbench();
  const d = directionSummary(bundle.appendix_h_core);
  if (!d) return null;
  const rows = d.rows.map((r) => ({
    h: `${r.horizon}개월`,
    always: r.alwaysUp ? fmt.d2(r.alwaysUp[0]) : "—",
    b0: range2(r.b0),
    news: range2(r.newsHit),
    up: r.predictedUpShare ? `${fmt.share1(r.predictedUpShare[0])}~${fmt.share1(r.predictedUpShare[1])}` : "—",
    constant: r.allConstantUp,
  }));
  return (
    <section className="mt-10" aria-labelledby="dir-title">
      <h2 id="dir-title" className={H2}>
        <Term id="directionHit">방향 예측</Term>: 오를지 내릴지는 맞혔나 <Badge tone="caution">탐색적</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        오차 크기가 아니라 상승(&gt; 0)·하락만 맞히는지 봤습니다. 상승기가 많아 ‘항상 상승’ 기준선의 적중률이 이미 높으므로 반드시 그 값과 비교합니다.
      </p>
      <Panel className="mt-4" title="적중률 범위: 뉴스 모델 vs 뉴스 없는 B0 vs ‘항상 상승’" description="뉴스 4가지 측정 × 모델 3가지의 최소~최대입니다.">
        <DataTable
          caption="방향 적중률, 예측 기간별"
          rows={rows}
          columns={[
            { key: "h", label: "예측 기간", className: "whitespace-nowrap font-semibold" },
            { key: "always", label: "‘항상 상승’", align: "right" },
            { key: "b0", label: "B0 (뉴스 없음)", align: "right" },
            { key: "news", label: "B1·B2 (뉴스)", align: "right" },
            { key: "up", label: "‘상승’ 예측 비율", align: "right" },
          ]}
        />
        <ul className="mt-4 list-disc space-y-1.5 pl-5 text-sm text-ink-2 marker:text-muted">
          <li>
            6개월 뉴스 모델의 적중률({range2(d.h6.newsHit)})은 ‘항상 상승’({d.h6.alwaysUp ? fmt.d2(d.h6.alwaysUp[0]) : "—"})보다 조금 높지만, 뉴스 없는 B0({range2(d.h6.b0)})도 같은 수준이라 뉴스가 더한 것은 없었습니다.
          </li>
          <li>{d.h24.allConstantUp ? "24개월은 모든 모델이 모든 경우 ‘상승’을 예측해 적중률이 ‘항상 상승’과 같았습니다." : "24개월 결과는 표를 참고하세요."}</li>
          <li>Pesaran–Timmermann 검정은 구·월 행이 서로 독립이라고 가정해 p값이 과하게 작게 나옵니다. 그래서 p값은 결론에 쓰지 않았습니다.</li>
        </ul>
      </Panel>
    </section>
  );
}

/* ---------- Step 6: news-only (location) and added features B0v / B0g / B0t ---------- */

export function AddedFeaturesPanel() {
  const { bundle } = useWorkbench();
  const n = newsOnlyLocationSummary(bundle.appendix_h_core);
  const a = featureAdditionsSummary(bundle.appendix_h_core);
  const g = searchTrendsSummary(bundle.appendix_h_ts);
  if (!n || !a) return null;
  const rows = (cs: typeof a.b0v, sub: string): IntervalRow[] =>
    cs.map((c) => ({ label: c.model, sub: `${sub} · 블록 ${c.effective_nonoverlap_blocks}개`, value: c.mean_error_difference_pp, ci: c.ci_95 ?? null, pending: ciPendingText(c), tone: toneOf(c.ci_95) }));
  const worse = n.worse[0];
  const better = a.b0vBetter[0];
  return (
    <section className="mt-10" aria-labelledby="add-title">
      <h2 id="add-title" className={H2}>
        변수를 바꿔 다시: 뉴스만·관심도·강남 파급·검색량 <Badge tone="caution">탐색적 · 6개월</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        문헌이 제안한 변수를 하나씩 더해 같은 모델의 오차 차이(변형 − 기준)를 봤습니다. 음수면 변형이 나은 것이고, 12·24개월은 블록이 부족해 구간을 보류했습니다.
      </p>
      <Takeaways
        items={[
          {
            figure: worse ? `뉴스만 ${worse.model} ${fmt.pp2(worse.mean_error_difference_pp)}` : "뉴스만: 이득 없음",
            text: `위치 지수로 만든 뉴스만 모델은 구만 아는 모델(G0)보다 나은 경우가 ${n.better.length}건이었고, ${worse ? `${worse.model}은 ${fmt.ci(worse.ci_95)}로 유의하게 나빴습니다.` : "모두 0을 포함했습니다."}`,
            source: "appendix_h_core · 뉴스만 − G0 (6개월)",
          },
          {
            figure: better ? `B0v ${better.model} ${fmt.pp3(better.mean_error_difference_pp)}` : "B0v: 이득 없음",
            text: `기사 수가 평소보다 늘었는지(관심도 충격)를 더한 B0v는 ${better ? `${better.model}만 ${fmt.ci(better.ci_95, 3)}로 작게 나아졌고` : "구간이 모두 0을 포함했고"}, 강남3구 상승률(강남 파급)을 더한 B0g는 ${a.b0gIncludingZero}/${a.b0g.length}가 0을 포함했습니다.`,
            source: "appendix_h_core · B0v/B0g − B0 (6개월)",
          },
          {
            figure: g ? `B0t 0 포함 ${g.holdoutIncludingZero}/${g.holdout.length}` : "검색량 없음",
            text: g ? `Google Trends 검색량을 더한 B0t는 6개월 holdout에서 모두 0을 포함했습니다. 앞의 두 검색어는 값이 거의 0이었습니다.` : "",
            source: "appendix_h_ts · B0t − B0 (6개월 holdout)",
          },
        ]}
      />
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel title="뉴스만 모델 − 구만 아는 모델 (G0)" description="뉴스 논조·기사 수만 쓴 모델이 구 이름만 아는 모델을 이기는지입니다. 양수면 뉴스만 모델이 나쁩니다.">
          <IntervalPlot ariaLabel="위치 개체명 지수 뉴스만 모델과 G0의 6개월 오차 차이" negativeLabel="뉴스만이 나음" positiveLabel="G0가 나음" rows={rows(n.vsG0, "뉴스만 − G0")} />
        </Panel>
        <Panel title="B0v (관심도 충격) − B0" description="log(기사 수 / 직전 12개월 평균 기사 수)를 더했습니다.">
          <IntervalPlot ariaLabel="B0v와 B0의 6개월 오차 차이" negativeLabel="B0v가 나음" positiveLabel="B0가 나음" digits={3} rows={rows(a.b0v, "B0v − B0")} />
        </Panel>
        <Panel title="B0g (강남 파급) − B0" description="강남·서초·송파의 기준 월 직전 6·12개월 변동률 평균을 더했습니다.">
          <IntervalPlot ariaLabel="B0g와 B0의 6개월 오차 차이" negativeLabel="B0g가 나음" positiveLabel="B0가 나음" digits={3} rows={rows(a.b0g, "B0g − B0")} />
        </Panel>
        {g && (
          <Panel title={<>B0t (<Term id="googleTrends" />) − B0</>} description={`검색어 ${g.terms.length}개, ${g.first}~${g.last} 월별. B0 재현 확인 ${g.replicated ? "통과" : "실패"}.`}>
            <IntervalPlot ariaLabel="B0t와 B0의 6개월 holdout 오차 차이" negativeLabel="B0t가 나음" positiveLabel="B0가 나음" digits={3} rows={rows(g.holdout, "B0t − B0")} />
            <p className="mt-3 text-xs text-muted">
              {g.terms.map((x) => `${x.label} 평균 ${fmt.d1(x.mean)}(값 2 이하 ${fmt.share1(x.share_le_2)})`).join(" · ")}. 시험 이전 반복 검증을 합친 값에서는 {g.rollingBetter.map((c) => `${c.model} ${fmt.pp3(c.mean_error_difference_pp)} ${fmt.ci(c.ci_95, 3)}`).join(", ") || "개선 없음"}만 구간이 0을 벗어났지만 보정하지 않은 여러 비교 중 하나입니다.
            </p>
          </Panel>
        )}
      </div>
      <p className="mt-3 text-xs text-muted">
        B0v·B0g는 같은 실행의 B0 예측을 그대로 재현했습니다({a.identical ? "확인" : "불일치"}). {bundle.appendix_h_core?.notice}
      </p>
    </section>
  );
}

/* ---------- Step 6: signal search (appendix I, hypothesis generation) ---------- */

const pLabel = (v: number | null | undefined) => (v === null || v === undefined ? "—" : fmt.p(v));
const tl = (t: { measure: string; horizon_months: number; target: string; subgroup: string }) =>
  `${SS_TARGETS[t.target] ?? t.target} · ${t.horizon_months}개월${t.subgroup !== "all" ? ` · ${SS_SUBGROUPS[t.subgroup] ?? t.subgroup}` : ""}`;

export function SignalSearchPanel() {
  const { bundle } = useWorkbench();
  const s = signalSearchSummary(bundle.signal_search);
  if (!s) return null;
  const c = SIGNAL_CAVEATS;
  const rows = s.survivors.map((t) => {
    const v = survivorVerdict(t);
    return {
      영역: tl(t),
      측정: SS_MEASURES[t.measure] ?? t.measure,
      모델: t.model,
      diff: t.diff,
      ci: t.ci_95,
      q: t.bh_q,
      favors: SS_FAVORS[t.favors] ?? t.favors,
      verdict: v.text,
      tone: v.tone,
    };
  });
  const all = (bundle.signal_search?.tests ?? []).map((t) => ({
    영역: tl(t),
    측정: SS_MEASURES[t.measure] ?? t.measure,
    모델: t.model,
    group: `${t.group} − ${t.reference_group}`,
    diff: t.diff,
    ci: t.ci_95,
    p: t.dm_p,
    q: t.bh_q,
    survives: t.survives_fdr_10pct,
    favors: SS_FAVORS[t.favors] ?? t.favors,
  }));
  return (
    <section className="mt-10" aria-labelledby="ss-title">
      <h2 id="ss-title" className={H2}>
        신호 탐색(가설 발굴) <Badge tone="caution">탐색적</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        시험 기간을 이미 본 뒤, 사전 설정한 {s.family}개 검정을 한 묶음으로 <Term id="fdr" /> {s.fdrPct}%에 맞춰 보정했습니다. 목적은 결론이 아니라 다음에 새 자료로 확인할 <Term id="exploratory">가설</Term>을 고르는 것입니다.
      </p>
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <Stat label="검정 묶음" value={`${s.family}개`} note="시도한 비교를 모두 공개" />
        <Stat label="원래 p < 0.05" value={`${s.rawP}개`} note="보정 전" />
        <Stat label={`보정 후 남은 것(FDR ${s.fdrPct}%)`} value={`${s.survive}개`} note={`뉴스 쪽 ${s.survivorsOnNews}, B0 쪽 ${s.survivorsOnB0}`} />
      </div>
      <Caveat className="mt-4" title="보정을 통과했다고 뉴스 정보가 있다는 뜻은 아닙니다">
        1개월 예측에서는 B0와 B1 모두 과거 평균(MAE {c.meanMae1m})보다 나빴습니다(B0 {fmt.d2(s.m1B0Mae[0])}~{fmt.d2(s.m1B0Mae[1])}, B1 {fmt.d2(s.m1B1Mae[0])}~{fmt.d2(s.m1B1Mae[1])}). 즉 ‘뉴스가 B0보다 낫다’는 것은 모두가 상수 예측보다 못한 모델들 사이의 차이입니다. 랜덤포레스트·XGBoost의 1개월 개선은 뉴스를 무작위로 섞은 <Term id="placebo" />로도 같은 크기로 재현됐고, 유일하게 검사를 통과한 선형회귀·위치 지수({c.placeboPassGain})는 LLM 측정에서만 나와 사후 지식 가능성이 남습니다.
      </Caveat>
      <Panel className="mt-6" title={`보정 후 남은 ${s.survive}개와 독립 검증 뒤 판단`} description="차이 = 같은 모델의 (뉴스 변수군 − B0) 절대오차. 음수면 뉴스 쪽이 낫습니다(거래량은 로그 변화 × 100 기준). 95% 구간은 블록 부트스트랩입니다.">
        <DataTable
          caption="FDR 10%를 통과한 신호와 검증 뒤 판단"
          rows={rows}
          columns={[
            { key: "영역", label: "대상 · 기간", className: "whitespace-nowrap" },
            { key: "측정", label: "측정", className: "whitespace-nowrap" },
            { key: "모델", label: "모델", className: "whitespace-nowrap" },
            { key: "diff", label: "차이(%p)", align: "right", className: "tnum whitespace-nowrap", render: (r) => fmt.signed2(r.diff) },
            { key: "ci", label: "95% 구간", align: "right", className: "tnum whitespace-nowrap", render: (r) => fmt.ci(r.ci) },
            { key: "q", label: "BH q", align: "right", className: "tnum", render: (r) => pLabel(r.q) },
            { key: "favors", label: "유리한 쪽", className: "whitespace-nowrap" },
            {
              key: "verdict",
              label: "검증 뒤 판단",
              className: "min-w-[16rem]",
              render: (r) => <span className="seal-inline">{r.verdict}</span>,
            },
          ]}
        />
        <p className="mt-3 text-xs text-muted">
          3개월 집값 선형회귀 2건은 뉴스가 오히려 나빴고(B0 쪽), 주제별 논조 1건(랜덤포레스트 6개월)은 q가 0.1 아래이지만 단일 검정입니다. 전세가·구 묶음·상승·하락기 부분집단은 보정 뒤 남은 것이 없습니다.
        </p>
      </Panel>
      <Caveat className="mt-4" tone="info" title="해석">
        <strong>{c.conclusion}.</strong> 뉴스가 현재 시장 상황을 빨리 전하는 <Term id="nowcasting" /> 문헌과 같은 방향이지만, {c.hypothesisOnly}.
      </Caveat>
      <Disclosure title={`시도한 ${s.family}개 검정 전부 보기`} className="mt-4">
        <p className="mb-3 text-xs text-muted">{bundle.signal_search?.notice}</p>
        <DataTable
          caption="신호 탐색 전체 검정"
          maxHeight={480}
          rows={all}
          highlight={(r) => r.survives}
          columns={[
            { key: "영역", label: "대상 · 기간 · 부분집단", className: "whitespace-nowrap" },
            { key: "측정", label: "측정", className: "whitespace-nowrap" },
            { key: "모델", label: "모델", className: "whitespace-nowrap" },
            { key: "group", label: "비교", className: "whitespace-nowrap" },
            { key: "diff", label: "차이", align: "right", className: "tnum whitespace-nowrap", render: (r) => fmt.signed2(r.diff) },
            { key: "ci", label: "95% 구간", align: "right", className: "tnum whitespace-nowrap", render: (r) => fmt.ci(r.ci) },
            { key: "p", label: "DM p", align: "right", className: "tnum", render: (r) => pLabel(r.p) },
            { key: "q", label: "BH q", align: "right", className: "tnum", render: (r) => pLabel(r.q) },
            { key: "survives", label: "보정 후", className: "whitespace-nowrap", render: (r) => (r.survives ? <Badge tone="caution">남음</Badge> : <span className="text-muted">탈락</span>) },
            { key: "favors", label: "유리한 쪽", className: "whitespace-nowrap" },
          ]}
        />
      </Disclosure>
    </section>
  );
}
