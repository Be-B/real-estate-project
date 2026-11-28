/**
 * Exploratory blocks for the proposal items that were not done in the first release
 * (plan_tests, feature_groups, eda_extras, youtube_llm). Every number is derived from
 * the bundle in lib/derived.ts; each component returns null when its block is absent.
 */
import { useMemo } from "react";
import { ColumnChart, HBarChart, TimeSeriesChart } from "@/components/charts";
import { Caveat, ChartBlock, DataTable, KeyValueList, Legend, Panel, Stat, Takeaways } from "@/components/common";
import { IntervalPlot, type IntervalRow } from "@/components/IntervalPlot";
import { Badge } from "@/components/ui/badge";
import { Disclosure } from "@/components/ui/disclosure";
import { useChartTheme } from "@/lib/chartTheme";
import { useWorkbench } from "@/lib/context";
import { FEATURE_LABELS } from "@/lib/data";
import {
  ciAboveZero,
  ciBelowZero,
  ciPendingText,
  dongMatchingSummary,
  effectBoundsSummary,
  featureGroupSummary,
  kpiSummary,
  MEASURE_LABELS,
  rq3Summary,
  seasonalitySummary,
  shapSummary,
  youtubeLlmSummary,
  youtubeLlmVsProxy,
} from "@/lib/derived";
import { fmt, monthLabel } from "@/lib/format";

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
        {monthLabel(range.start)}~{monthLabel(range.end)} 서울 월별 가격 중앙값(25개 구의 면적당 가격 중앙값)과 월별 거래 수 합계를 STL(주기 12, robust)로 추세·계절·잔차로 나눴습니다. 예측 피처로 쓰지 않은 설명용 분석입니다.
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
        보조 실험 Y1: 댓글 LLM 라벨 지수 <Badge tone="caution">탐색적</Badge>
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
        군집 번호·정책 이벤트 피처 (B0c, B0p) <Badge tone="caution">탐색적 · {months}개월 예측</Badge>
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
        SHAP: 모델은 무엇에 기댔나 <Badge tone="caution">설명용 · 인과 아님</Badge>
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
        {bundle.plan_tests?.rq3.clustering.training_end}까지로 적합한 K-means {bundle.plan_tests?.rq3.clustering.selected_k}유형({Object.entries(r.districtsPerType).map(([n, d]) => `${n} ${d}개 구`).join(", ")})을 써서, 24개월 변동률을 뉴스 논조·유형·둘의 곱과 통제변수에 회귀하고 상호작용항 두 개가 함께 0인지 결합 Wald 검정을 했습니다. 표준오차는 Driscoll–Kraay(최대 시차 = 예측 기간)입니다. 직전 12개월 변동률 통제 때문에 표본은 {monthLabel(p.sample.first_month)}부터입니다.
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
        <Stat label="매수가 실제로 유리했던 비율" value={fmt.share1(k.baseRate)} note="기저 비율 · holdout" />
        <Stat label="모델 정밀도 (XGBoost B1)" value={fmt.d3(primary?.precision)} note={`매수 신호 ${fmt.share1(k.primaryBuyShare)} · 기저 비율과 같음`} />
        <Stat label="통념 규칙 정밀도" value={fmt.d3(conv.precision)} note={`매수 ${conv.buy_signals}행뿐 · 재현율 ${fmt.d3(conv.recall)}`} />
        <Stat label="평균 실현 이익 차이 (모델 − 통념)" value={fmt.pp2(pc.mean_advantage_difference_pp)} note={`신뢰구간 보류 (비중첩 블록 ${pc.effective_nonoverlap_blocks}개)`} />
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <Panel>
          <ChartBlock
            title="‘매수’ 신호를 낸 비율 (%)"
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
        효과 상한: 있더라도 얼마나 클 수 있나 <Badge tone="caution">탐색적 · {eb.horizon_months}개월</Badge>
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
        측정 개선: 동 이름으로 구 찾기 <Badge tone="caution">탐색적</Badge>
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
