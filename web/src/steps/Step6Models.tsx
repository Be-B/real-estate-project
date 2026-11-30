import { useMemo } from "react";
import { HBarChart, TimeSeriesChart } from "@/components/charts";
import { Caveat, ChartBlock, DataTable, DownloadCsv, Legend, Panel, Takeaways } from "@/components/common";
import { IntervalPlot } from "@/components/IntervalPlot";
import { ReadingGuide, Term } from "@/components/easy";
import { StepHeader } from "@/components/Shell";
import { SplitTimeline } from "@/components/SplitTimeline";
import { Badge } from "@/components/ui/badge";
import { Segmented } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useChartTheme, type ChartTheme } from "@/lib/chartTheme";
import { useWorkbench } from "@/lib/context";
import { GROUP_LABELS, type Comparison, type HistoryExtension, type HorizonRun, type YoutubeAuxExperiment } from "@/lib/data";
import { appendixJSummary, dongMatchingSummary, districtEffectsSummary, effectBoundsSummary, locationMatchingSummary, bestMetric, ciAboveZero, ciBelowZero, ciIncludesZero, ciPendingText, newsMeasureRuns, findHorizon, historyExtensionSummary, pick, findMetric, headlineModels, horizonSummary, MEAN_BASELINE, rollingDelta } from "@/lib/derived";
import { fmt, monthLabel } from "@/lib/format";
import { useFilters, useParam } from "@/lib/state";
import { AddedFeaturesPanel, DirectionPanel, DongMatchingModelPanel, FormalTestsPanel, EffectBoundsPanel, FeatureGroupsPanel, LocationMatchingModelPanel, OpinionOnlyPanel, ShapPanel, SignalSearchPanel, SopmiModelPanel } from "@/sections/PlanExtras";
import { AppendixJModelPanel, DistrictEffectsPanel } from "@/sections/AppendixJL";

const MODELS = ["선형회귀", "랜덤포레스트", "XGBoost"];
const GROUPS = ["S0", "B0", "B1", "B2"];

export function modelColor(t: ChartTheme, model: string) {
  const i = MODELS.indexOf(model);
  return i < 0 ? t.neutral : t.series[i];
}

function ModelLegend() {
  const t = useChartTheme();
  return (
    <Legend
      items={[
        { label: "단순 기준선", color: t.neutral, kind: "box" },
        ...MODELS.map((m) => ({ label: m, color: modelColor(t, m), kind: "box" as const })),
      ]}
    />
  );
}

function StatusBadge({ row }: { row: Pick<Comparison, "ci_95" | "effective_nonoverlap_blocks"> }) {
  const pending = ciPendingText(row);
  return pending ? <Badge tone="caution">{pending}</Badge> : <Badge tone="info">95% 구간 {fmt.ci(row.ci_95)}</Badge>;
}

function prevMonth(m: string) {
  const [y, mo] = m.split("-").map(Number);
  return mo === 1 ? `${y - 1}-12` : `${y}-${String(mo - 1).padStart(2, "0")}`;
}

function nextMonth(m: string) {
  const [y, mo] = m.split("-").map(Number);
  return mo === 12 ? `${y + 1}-01` : `${y}-${String(mo + 1).padStart(2, "0")}`;
}

const HORIZON_OPTIONS = [
  { value: "24", label: "24개월 · 주 결과" },
  { value: "6", label: "6개월 · 탐색" },
  { value: "12", label: "12개월 · 탐색" },
];

export function Step6Models() {
  const { bundle } = useWorkbench();
  const [raw, setRaw] = useParam("h");
  const available = HORIZON_OPTIONS.filter((o) => o.value === "24" || findHorizon(bundle, Number(o.value)));
  const horizon = available.some((o) => o.value === raw) ? (raw as string) : "24";
  const run = horizon === "24" ? undefined : findHorizon(bundle, Number(horizon));
  const eb = effectBoundsSummary(bundle.effect_bounds, bundle);
  const dm = dongMatchingSummary(bundle.dong_matching, bundle);
  const loc = locationMatchingSummary(bundle.location_matching, bundle);
  const jj = appendixJSummary(bundle.appendix_j);
  const ds = districtEffectsSummary(bundle.district_effects);
  return (
    <>
      <StepHeader n={6} />
      {available.length > 1 && (
        <div className="-mt-2 mb-6 flex flex-wrap items-end gap-x-4 gap-y-2">
          <Segmented label="예측 기간" value={horizon} onValueChange={(v) => setRaw(v === "24" ? null : v)} options={available} className="w-full sm:w-[30rem]" />
          <p className="max-w-[46ch] text-xs text-muted">
            24개월은 사전 설계한 주 결과입니다. 6·12개월은 시험 기간을 본 뒤 예측 기간만 바꾼 <Term id="exploratory">탐색적</Term> 재분석입니다.
          </p>
        </div>
      )}
      {run ? <HorizonView run={run} /> : <MainHorizon />}

      {bundle.history_extension && <HistoryExtensionPanel ext={bundle.history_extension} />}

      <ClassifierModelPanel months={Number(horizon)} />

      <EffectBoundsPanel />

      <DongMatchingModelPanel />

      <LocationMatchingModelPanel />

      <SopmiModelPanel />

      <OpinionOnlyPanel />

      <FormalTestsPanel />

      <DirectionPanel />

      <AddedFeaturesPanel />

      <YoutubeExperimentPanel />

      <FeatureGroupsPanel months={Number(horizon)} />

      <ShapPanel />

      <SignalSearchPanel />

      <AppendixJModelPanel />

      <DistrictEffectsPanel />

      <Caveat className="mt-6" title="RQ2를 읽는 법">
        뉴스(사전 지수·한국어 분류 모델 지수 모두)·토픽·댓글 변수의 이득은 어느 예측 기간에서도 신뢰구간으로 확인되지 않았습니다. 6개월 S0 트리 모델이 과거 평균보다 나았다는 결과는 사후에 추가한 변수군과 보정 없는 다중
        비교에서 나온 탐색적 신호였고,{" "}
        {bundle.history_extension ? "학습 이력을 2011년부터로 늘리자 2022년 이후 시험에서 사라져 견고하지 않았습니다. " : "다음 독립 검증에서 확인할 가설입니다. "}
        {eb && `뉴스 효과가 있더라도 6개월 최대 ${fmt.d2(eb.news.largest_compatible_improvement_pp)}%p이고, ${eb.maxCaseStillWorse ? "그만큼 좋아져도 그 모델의 MAE는 과거 평균보다 나쁩니다. " : "그만큼 좋아지면 과거 평균과 비슷해집니다. "}`}
        {dm && (dm.excluding.length === 0 ? "동 이름으로 구를 더 찾은 지수에서도 6개월 비교가 모두 B0와 구별되지 않았습니다. " : "동 이름으로 구를 더 찾은 지수에서 구간이 0을 벗어난 비교가 있었지만 탐색적 신호로만 둡니다. ")}
        {bundle.location_matching && `빅카인즈 위치 개체명으로 구 배정을 거의 완성해도(서울 값 대체 ${fmt.share1(bundle.location_matching.seoul_fallback_share.primary)}) 6개월 비교가 ${loc && loc.includingZeroB0 === loc.vsB0.length ? "모두 B0와 구별되지 않았고, 결론은 측정이 서울 값에 묻혀서 생긴 것이 아닙니다. " : "대부분 B0와 구별되지 않았습니다. "}`}
        {jj && `검색어를 넓히고 본문 앞부분까지 읽으면 6개월 랜덤포레스트 B1의 개선이 섞은 뉴스보다 컸지만 그 모델은 과거 평균보다 약 ${fmt.d1(jj.per[0].rfVsMean?.mean_error_difference_pp)}%p 나빠 실질 이득은 아니었습니다. `}
        {bundle.sopmi && "자동으로 만든 감성 사전은 점수가 긍정 쪽으로 쏠려 측정이 작동하지 않았습니다. "}
        {bundle.opinion_only && "뉴스만·유튜브만 모델도 구만 아는 G0이나 과거 평균보다 나은 경우가 없었고, 유튜브만 모델은 일부에서 유의하게 나빴습니다. "}
        {ds && `구별로 쪼개도 주 측정치의 구별 차이 안정성(ρ ${fmt.d2(ds.primaryRf.rho)})은 섞은 뉴스(ρ ${fmt.d2(ds.primaryRf.placeboRho)})와 비슷해 뉴스가 만든 차이로 보기 어렵습니다. `}
        모든 결과는 회고 분석이며 매수 권고가 아닙니다.
      </Caveat>
    </>
  );
}

function MainHorizon() {
  const { bundle, panel } = useWorkbench();
  const firstMonth = panel.months[0];
  const trainEnd = bundle.research.training_end;
  const t = useChartTheme();
  const exp = bundle.experiment;
  const rolling = exp.rolling_validation;
  const coverage = exp.evaluation_coverage;
  const mean = findMetric(bundle.metrics, MEAN_BASELINE, "baseline");
  const best = bestMetric(bundle.metrics);
  const gain = bundle.research.news_model_gain.comparisons;
  const xgbB1 = gain.find((c) => c.model === "XGBoost" && c.feature_group === "B1");
  const xgbB2 = gain.find((c) => c.model === "XGBoost" && c.feature_group === "B2");
  const rB1 = rollingDelta(bundle, "XGBoost", "B1", "B0");
  const rB2 = rollingDelta(bundle, "XGBoost", "B2", "B0");
  const headline = headlineModels(bundle);
  const worseNews = ["B0", "B1", "B2"].every((g) => MODELS.every((m) => (findMetric(bundle.metrics, m, g)?.mae_pp ?? 0) > (mean?.mae_pp ?? Infinity)));

  const holdoutRows = useMemo(() => {
    const order = (g: string) => (g === "baseline" ? -1 : GROUPS.indexOf(g));
    return [...bundle.metrics]
      .sort((a, b) => order(a.feature_group) - order(b.feature_group) || MODELS.indexOf(a.model) - MODELS.indexOf(b.model))
      .map((m) => ({ ...m, label: m.feature_group === "baseline" ? m.model : `${m.feature_group} · ${m.model}` }));
  }, [bundle.metrics]);

  const timelineRows = [
    {
      title: "최종 holdout",
      bands: [
        { label: "학습 (예측 기준월)", start: firstMonth, end: trainEnd, kind: "train" as const },
        { label: "정답 성숙 대기", start: nextMonth(trainEnd), end: exp.last_training_label_available_month ?? "2021-12", kind: "gap" as const, note: "학습 정답이 시험 기간 가격을 쓰지 않도록 비움" },
        { label: "시험", start: coverage?.requested_start ?? "2022-01", end: coverage?.requested_end ?? "2024-10", kind: "test" as const },
      ],
    },
    ...(rolling
      ? [
          {
            title: "반복 검증 (학습 구간 안)",
            bands: rolling.folds.map((f) => ({ label: `${f.fold}회차`, start: f.start, end: f.end, kind: "fold" as const, note: `학습 ${f.train_months}개월 · 평가 ${f.n_test}행` })),
          },
        ]
      : []),
    ...(bundle.youtube_aux?.experiments ?? []).map((e) => {
      const m = e.metrics?.[0];
      return {
        title: `보조 Y1 · ${e.horizon_months}개월`,
        bands: [
          { label: "학습", start: e.origin_start ?? "2020-01", end: m?.train_end ?? "2022-01", kind: "train" as const },
          { label: "시험", start: m?.test_start ?? "2023-07", end: m?.test_end ?? "2026-04", kind: "test" as const },
        ],
      };
    }),
  ];

  return (
    <>
      <Takeaways
        items={[
          {
            figure: `${fmt.d3(best.mae_pp)}%p`,
            text: (
              <>
                가장 낮은 <Term id="holdout" /> <Term id="mae" />는 {best.feature_group} {best.model}이었습니다(<Term id="baseline">과거 평균</Term> {fmt.d3(mean?.mae_pp)}%p). <Term id="s0" />는 holdout을 본 뒤 추가한 변수군이라 최종 모델 확증이 아닙니다.
              </>
            ),
            source: "모델 평가 지표",
          },
          {
            figure: `${fmt.pp3(xgbB1?.mean_error_difference_pp)} / ${fmt.pp3(xgbB2?.mean_error_difference_pp)}`,
            text: (
              <>
                holdout에서 같은 <Term id="xgboost" /> <Term id="b0" /> 대비 <Term id="b1" />·<Term id="b2" />의 월 가중 paired 오차 차이. 24개월 비중첩 블록이 {xgbB1?.effective_nonoverlap_blocks ?? 1}개라{" "}
                <Term id="ciWithheld">신뢰구간은 보류</Term>했습니다.
              </>
            ),
            source: "연구 진단 · 뉴스 추가 효과",
          },
          {
            figure: `${fmt.pp3(rB1)} / ${fmt.pp3(rB2)}`,
            text: (
              <>
                <Term id="rolling" />에서 XGBoost B1·B2의 B0 대비 MAE 차이. 뉴스는 조금 낮췄지만 토픽을 더하면 오히려 높아져, 기간에 걸친 일관된 개선 근거가 없습니다.
              </>
            ),
            source: "실험 기록 · 반복 검증",
          },
          {
            figure: worseNews ? "B0·B1·B2 < 기준선" : "기준선 비교",
            text: worseNews
              ? `거래·시차 변수를 넣은 B0 계열은 holdout에서 모든 모델이 과거 평균(${fmt.d3(mean?.mae_pp)}%p)보다 오차가 컸습니다. RQ2의 ‘상한 < 0’ 기준은 판정할 수 없습니다.`
              : "B0 계열 일부가 과거 평균보다 낮았습니다. RQ2 기준은 신뢰구간이 필요합니다.",
            source: "모델 평가 지표",
          },
        ]}
      />

      <Panel className="mt-8" title="시간 분할과 누수 방지" description="예측 기준월이 학습 구간이면 그 24개월 뒤 정답이 시험 시작 전에 확정되도록 간격을 두었습니다. 막대에 포인터를 올리면 기간이 나옵니다.">
        <ReadingGuide
          className="mb-4"
          items={[
            "가로 = 시간(2014~2026년)입니다. 한 줄이 실험 하나이고, 막대마다 이름(학습·정답 성숙 대기·시험)이 붙어 있습니다.",
            <>
              ‘학습’ 기간으로 배우고, ‘정답 성숙 대기’는 일부러 비워 두고(<Term id="purge" />), 그 뒤 ‘시험’ 기간으로만 채점합니다. 시험 기간 정보는 학습에 전혀 쓰지 않았습니다.
            </>,
            <>
              ‘반복 검증’ 줄의 막대들은 학습 기간 안에서 미리 해 본 작은 시험들입니다(<Term id="rolling" />).
            </>,
          ]}
        />
        <SplitTimeline first="2014-01" last="2026-10" rows={timelineRows} />
        <p className="mt-3 text-sm text-ink-2">
          공표 지연 {exp.reporting_lag_months_assumed ?? 1}개월 가정. 시험 기간 {coverage?.requested_month_count}개월의 요청 {fmt.int(coverage?.requested_window_rows)}개 구·월 중 정답과 공통
          기준선이 모두 있는 {fmt.int(coverage?.evaluated_rows)}행을 모든 모델이 똑같이 평가했습니다.
        </p>
      </Panel>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <Panel>
          <ChartBlock
            title={
              <>
                <Term id="holdout" /> <Term id="mae" /> ({exp.horizon_months}개월 변동률, <Term id="pp">%p</Term>)
              </>
            }
            description="세로선은 과거 평균 기준선입니다. 선의 왼쪽일수록 기준선보다 낫습니다."
            howToRead={[
              "막대 길이 = 시험 기간의 평균 오차(MAE)입니다. 짧을수록 잘 맞힌 것입니다.",
              <>
                세로선 = <Term id="baseline" />입니다. 막대가 이 선을 넘어 길면, ‘과거 평균을 그대로 찍는’ 단순 규칙보다 더 많이 틀렸다는 뜻입니다.
              </>,
              <>
                색은 모델 종류(<Term id="linearRegression" />·<Term id="randomForest" />·<Term id="xgboost" />), 앞의 글자는 <Term id="featureGroups" />입니다.
              </>,
            ]}
            legend={<ModelLegend />}
            footnote="단일 holdout 결과만으로 최종 모델을 채택하지 않습니다. 튜닝은 하지 않았습니다."
            table={
              <DataTable
                caption="holdout 지표"
                rows={holdoutRows.map((m) => ({ 설정: m.label, MAE: m.mae_pp, RMSE: m.rmse_pp, R2: m.r2 ?? null, 시험행: m.n_test }))}
                columns={[
                  { key: "설정", label: "설정" },
                  { key: "MAE", label: "MAE(%p)", align: "right" },
                  { key: "RMSE", label: "RMSE(%p)", align: "right" },
                  { key: "R2", label: "R²", align: "right" },
                  { key: "시험행", label: "시험 행", align: "right" },
                ]}
              />
            }
          >
            <HBarChart
              data={holdoutRows}
              categoryKey="label"
              valueKey="mae_pp"
              colorFor={(r) => modelColor(t, String(r.model))}
              refX={mean?.mae_pp}
              valueFormatter={(v) => v.toFixed(1)}
              domain={[0, "auto"]}
              categoryWidth={150}
              ariaLabel="모델·변수군별 holdout MAE"
            />
          </ChartBlock>
        </Panel>
        <Panel title="holdout과 반복 검증을 나란히" description="결과 문서의 대표 6개 설정. 두 평가의 순위가 다릅니다.">
          <DataTable
            caption="holdout vs rolling"
            rows={headline.map((r) => ({
              설정: r.feature_group === "baseline" ? r.model : `${r.feature_group} ${r.model}`,
              변수: GROUP_LABELS[r.feature_group]?.split(" · ")[1] ?? "성숙한 학습 목표 평균",
              holdout: r.holdout,
              rolling: r.rolling,
            }))}
            columns={[
              { key: "설정", label: "설정", className: "whitespace-nowrap font-medium" },
              { key: "변수", label: "변수" },
              { key: "holdout", label: "holdout", align: "right", render: (r) => fmt.d3(r.holdout as number) },
              { key: "rolling", label: "rolling", align: "right", render: (r) => fmt.d3(r.rolling as number) },
            ]}
            highlight={(r) => r["설정"] === `${best.feature_group} ${best.model}`}
          />
          {rolling && (
            <p className="mt-3 text-xs text-muted">
              반복 검증: 요청 {rolling.requested_folds}회 중 학습 월 24개 이상을 충족한 {rolling.eligible_folds}회, {rolling.folds[0]?.start}~{rolling.folds.at(-1)?.end}의{" "}
              {fmt.int(rolling.summary[0]?.n_test)}행. 고정 설정의 진단이며 미열람 시험이 아닙니다.
            </p>
          )}
        </Panel>
      </div>

      <Panel className="mt-6" title="뉴스 변수를 더하기 전후: 같은 모델의 오차 차이" description="B1(기사 수·방향 점수) 또는 B2(+토픽)의 절대오차 − 같은 모델 B0의 절대오차를 월별로 평균. 음수면 뉴스가 오차를 줄였습니다.">
        <ReadingGuide
          className="mb-3"
          items={[
            "점 = (뉴스를 더한 모델의 오차) − (같은 모델, 뉴스 없는 B0의 오차)입니다.",
            "0보다 왼쪽(음수)이면 뉴스를 더해 덜 틀렸다는 뜻, 오른쪽(양수)이면 더 틀렸다는 뜻입니다.",
            <>
              모든 점이 비어 있는 것은 <Term id="ciWithheld" /> 때문입니다. 겹치지 않는 24개월 조각이 너무 적어 구간을 만들지 않았고, 점의 위치만으로는 우열을 말하지 않습니다.
            </>,
          ]}
        />
        <IntervalPlot
          ariaLabel="뉴스 추가 전후 오차 차이. 모든 행의 신뢰구간이 보류됨"
          negativeLabel="뉴스 추가가 나음"
          positiveLabel="B0가 나음"
          digits={3}
          rows={gain.map((c) => ({
            label: `${c.model} ${c.feature_group}`,
            sub: `vs ${c.reference_group ?? "B0"} · ${fmt.int(c.paired_rows)}행`,
            value: c.mean_error_difference_pp,
            ci: c.ci_95 ?? null,
            pending: ciPendingText(c),
          }))}
        />
        <p className="mt-3 text-sm text-ink-2">
          빈 점은 구간 없이 점추정만 있다는 뜻입니다. 시험 {gain[0]?.months}개월을 {gain[0]?.block_months}개월 블록으로 나누면 비중첩 블록이 {gain[0]?.effective_nonoverlap_blocks}개뿐이라 사전 규칙(5개 이상)에 따라
          부트스트랩 구간을 만들지 않았습니다.
        </p>
      </Panel>

      <Panel className="mt-6" title="모델 − 과거 평균 기준선의 오차 차이" description="양수면 기준선이 더 정확했습니다. 같은 이유로 모든 구간이 보류됐습니다.">
        <DataTable
          caption="기준선 대비 오차 차이"
          rows={bundle.research.diagnostics.model_error_comparison.models.map((c) => ({ ...c, 설정: `${c.feature_group} ${c.model}` }))}
          columns={[
            { key: "설정", label: "설정", className: "whitespace-nowrap" },
            { key: "mean_error_difference_pp", label: "차이(%p)", align: "right", render: (r) => fmt.pp2(r.mean_error_difference_pp as number) },
            { key: "paired_rows", label: "행", align: "right" },
            { key: "status", label: "구간 상태", render: (r) => <StatusBadge row={r as unknown as Comparison} /> },
          ]}
          maxHeight={340}
        />
      </Panel>

      <PredictionPanel />
    </>
  );
}

/* ---------------- exploratory 6 / 12-month reanalysis ---------------- */

function comparisonLabel(c: Comparison) {
  return c.feature_group === "baseline" ? c.model : `${c.feature_group} ${c.model}`;
}

function HorizonView({ run }: { run: HorizonRun }) {
  const { bundle } = useWorkbench();
  const t = useChartTheme();
  const notice = bundle.horizons?.notice;
  const s = horizonSummary(run);
  const hx = run.horizon_months === 6 && bundle.history_extension ? historyExtensionSummary(bundle.history_extension) : null;
  const best = [...s.better].sort((a, b) => a.mean_error_difference_pp - b.mean_error_difference_pp);
  const order = (g: string) => (g === "baseline" ? -1 : GROUPS.indexOf(g));
  const vsRows = [...run.vs_mean_baseline].sort((a, b) => order(a.feature_group) - order(b.feature_group) || MODELS.indexOf(a.model) - MODELS.indexOf(b.model));
  const allPending = s.pending.length === s.comparisons;
  const metricsRows = [...run.metrics]
    .sort((a, b) => order(a.feature_group) - order(b.feature_group) || MODELS.indexOf(a.model) - MODELS.indexOf(b.model))
    .map((m) => ({ ...m, label: m.feature_group === "baseline" ? m.model : `${m.feature_group} · ${m.model}` }));

  const takeaways = allPending
    ? [
        {
          figure: `블록 ${s.blocks}개 · 구간 보류`,
          text: `시험 ${run.test_months}개월을 ${run.vs_mean_baseline[0]?.block_months}개월 블록으로 나누면 비중첩 블록이 ${s.blocks}개라 ${s.comparisons}개 비교 모두 신뢰구간을 만들지 않았습니다.`,
          source: "연구 결과 문서 · 예측 기간 재분석",
        },
        {
          figure: s.s0TreeRange ? `${fmt.pp2(s.s0TreeRange[0])} ~ ${fmt.pp2(s.s0TreeRange[1])}` : "—",
          text: "S0 트리 모델의 과거 평균 대비 점추정. 6개월과 같은 방향이지만 구간이 없어 우열을 말하지 않습니다.",
          source: "예측 기간 재분석 (탐색적)",
        },
        {
          figure: `과거 평균 ${fmt.d3(s.meanBaseline)}%p`,
          text: `기준선 MAE. 학습 종료 ${run.train_end}, 시험 ${run.test_start}~${run.test_end}.`,
          source: "예측 기간 재분석 (탐색적)",
        },
      ]
    : [
        {
          figure: `${fmt.pp3(s.s0Rf?.mean_error_difference_pp)} ${fmt.ci(s.s0Rf?.ci_95, 3)}`,
          text: `S0 랜덤포레스트의 과거 평균 대비 오차 차이. S0 XGBoost도 ${fmt.pp3(s.s0Xgb?.mean_error_difference_pp)} ${fmt.ci(s.s0Xgb?.ci_95, 3)}로 구간 전체가 0보다 작았습니다.${hx?.holdoutNoModelExcludesZero ? ` 다만 학습 이력을 2011년부터로 늘리면 같은 시험 기간에서 랜덤포레스트 ${fmt.pp2(hx.holdoutS0Rf?.mean_error_difference_pp)} ${fmt.ci(hx.holdoutS0Rf?.ci_95)}로 구간이 0을 포함해 이 신호는 견고하지 않았습니다.` : ""}`,
          source: "연구 결과 문서 · 예측 기간 재분석",
        },
        {
          figure: `${s.comparisons}개 비교 중 ${s.better.length}개`,
          text: `과거 평균보다 구간 전체가 0 미만인 설정(${best.map(comparisonLabel).join(", ")}). 다중 비교를 보정하지 않은 탐색적 결과입니다.`,
          source: "예측 기간 재분석 (탐색적)",
        },
        {
          figure: `뉴스 ${s.newsIncludingZero} / ${s.newsComparisons} 비교 0 포함`,
          text: "같은 모델 B0에 뉴스(B1)·토픽(B2)을 더한 효과는 모든 비교에서 구간이 0을 포함했습니다.",
          source: "예측 기간 재분석 (탐색적)",
        },
        ...(s.derivedTreesAllWorse && s.derivedTreeRange
          ? [
              {
                figure: `${fmt.pp2(s.derivedTreeRange[0])} ~ ${fmt.pp2(s.derivedTreeRange[1])}`,
                text: "거래·시차 변수를 더한 B0·B1·B2 트리 모델은 모두 과거 평균보다 구간 전체가 0보다 커, 유의하게 나빴습니다.",
                source: "예측 기간 재분석 (탐색적)",
              },
            ]
          : []),
      ];

  return (
    <>
      <Takeaways items={takeaways} />
      <Caveat className="mt-6" title={`${run.horizon_months}개월 재분석은 탐색적 결과입니다 · 다중 비교 보정 없음`}>
        {notice}
        {hx?.holdoutNoModelExcludesZero && " 이 6개월 S0 결과는 학습 이력을 2011년부터로 늘린 재계산에서는 구간이 0을 포함해 유지되지 않았습니다(아래 ‘학습 이력 확장’)."}
      </Caveat>

      <Panel className="mt-6" title="시간 분할" description={`같은 패널과 고정 모델로 예측 기간만 ${run.horizon_months}개월로 바꿨습니다.`}>
        <SplitTimeline
          first="2014-01"
          last="2026-10"
          rows={[
            {
              title: `${run.horizon_months}개월 재분석`,
              bands: [
                { label: "학습", start: "2014-01", end: run.train_end, kind: "train" },
                { label: "정답 성숙 대기", start: nextMonth(run.train_end), end: prevMonth(run.test_start), kind: "gap" },
                { label: "시험", start: run.test_start, end: run.test_end, kind: "test" },
              ],
            },
          ]}
        />
        <p className="mt-3 text-sm text-ink-2">
          시험 {run.test_months}개월 · 공통 {fmt.int(run.metrics[0]?.n_test)}행 · {run.vs_mean_baseline[0]?.block_months}개월 블록 {s.blocks}개 · 과거 평균 MAE {fmt.d3(s.meanBaseline)}%p
        </p>
      </Panel>

      <Panel
        className="mt-6"
        title={`모델 − 과거 평균: ${run.horizon_months}개월 오차 차이와 95% 블록 구간`}
        description="음수면 과거 평균보다 오차가 작습니다. 강조한 행은 구간 전체가 0보다 작은 설정입니다."
      >
        <Legend
          items={[
            { label: "구간 전체가 0 미만", color: t.series[0], kind: "box" },
            { label: "그 밖의 설정", color: t.neutral, kind: "box" },
          ]}
        />
        <ReadingGuide
          className="mt-3"
          items={[
            "점 = (모델의 오차) − (과거 평균 규칙의 오차)입니다. 왼쪽(음수)이면 모델이 덜 틀렸고, 오른쪽이면 과거 평균이 덜 틀렸습니다.",
            <>
              가로선 = <Term id="ci">95% 구간</Term>(<Term id="blockBootstrap" />)입니다. 가로선 전체가 0의 한쪽에만 있으면 95% 수준에서 차이를 구별할 수 있고, 0을 가로지르면 구별할 수 없습니다.
            </>,
            <>
              비교가 많아 일부는 우연히 0을 벗어날 수 있습니다(<Term id="multipleComparisons" />). 그래서 강조된 줄 하나를 결론으로 쓰지 않습니다.
            </>,
          ]}
        />
        <div className="mt-3">
          <IntervalPlot
            ariaLabel={`${run.horizon_months}개월 예측의 모델별 과거 평균 대비 오차 차이`}
            negativeLabel="모델이 나음"
            positiveLabel="과거 평균이 나음"
            digits={3}
            rows={vsRows.map((c) => ({
              label: comparisonLabel(c),
              sub: `${fmt.int(c.paired_rows)}행 · ${c.months}개월`,
              value: c.mean_error_difference_pp,
              ci: c.ci_95 ?? null,
              pending: ciPendingText(c),
              tone: ciBelowZero(c.ci_95) ? "emphasis" : "muted",
            }))}
          />
        </div>
      </Panel>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
        <Panel title="뉴스 변수를 더하기 전후 (B1·B2 − B0)" description="같은 모델의 오차 차이. 음수면 뉴스 추가가 나았습니다.">
          <ReadingGuide
            className="mb-3"
            items={["점이 0보다 왼쪽이면 뉴스를 더해 덜 틀렸다는 뜻입니다. 가로선이 0을 가로지르면 뉴스를 더한 효과를 0과 구별할 수 없습니다."]}
          />
          <IntervalPlot
            ariaLabel={`${run.horizon_months}개월 뉴스 추가 전후 오차 차이`}
            negativeLabel="뉴스 추가가 나음"
            positiveLabel="B0가 나음"
            digits={3}
            rows={run.news_vs_b0.map((c) => ({
              label: `${c.model} ${c.feature_group}`,
              sub: `vs ${c.reference_group ?? "B0"} · ${fmt.int(c.paired_rows)}행`,
              value: c.mean_error_difference_pp,
              ci: c.ci_95 ?? null,
              pending: ciPendingText(c),
              tone: ciBelowZero(c.ci_95) ? "emphasis" : "default",
            }))}
          />
        </Panel>
        <Panel>
          <ChartBlock
            title={`${run.horizon_months}개월 MAE (%p)`}
            description="세로선은 과거 평균 기준선입니다."
            howToRead={["막대가 짧을수록 덜 틀린 것입니다. 세로선(과거 평균)보다 긴 막대는 단순 규칙보다 많이 틀린 설정입니다."]}
            legend={<ModelLegend />}
            table={
              <DataTable
                caption={`${run.horizon_months}개월 지표`}
                rows={metricsRows.map((m) => ({ 설정: m.label, MAE: m.mae_pp, RMSE: m.rmse_pp, 시험행: m.n_test }))}
                columns={[
                  { key: "설정", label: "설정" },
                  { key: "MAE", label: "MAE(%p)", align: "right" },
                  { key: "RMSE", label: "RMSE(%p)", align: "right" },
                  { key: "시험행", label: "시험 행", align: "right" },
                ]}
              />
            }
          >
            <HBarChart
              data={metricsRows}
              categoryKey="label"
              valueKey="mae_pp"
              colorFor={(r) => modelColor(t, String(r.model))}
              refX={s.meanBaseline ?? undefined}
              valueFormatter={(v) => v.toFixed(1)}
              domain={[0, "auto"]}
              categoryWidth={150}
              ariaLabel={`${run.horizon_months}개월 모델·변수군별 MAE`}
            />
          </ChartBlock>
        </Panel>
      </div>
    </>
  );
}

/* ---------------- selected district: test predictions vs actual ---------------- */

export function PredictionPanel() {
  const { bundle, panel } = useWorkbench();
  const t = useChartTheme();
  const { gu } = useFilters();
  const [rawSeries, setSeries] = useParam("pm");
  const preds = bundle.predictions;
  const options = preds.series.map((s, i) => ({ value: String(i), label: s.feature_group === "baseline" ? s.model : `${s.feature_group} · ${s.model}` }));
  const defaultIndex = Math.max(0, preds.series.findIndex((s) => s.model === "XGBoost" && s.feature_group === "B1"));
  const si = rawSeries !== null && options[Number(rawSeries)] ? Number(rawSeries) : defaultIndex;
  const code = panel.districts.find((d) => d.name === gu)?.code ?? "";
  const g = preds.by_gu[code];
  const meanIndex = preds.series.findIndex((s) => s.model === MEAN_BASELINE);
  const rows = g
    ? preds.months.map((m, i) => ({ month: m, y_true: g.y_true[i], y_pred: g.y_pred[si]?.[i] ?? null, y_mean: meanIndex >= 0 ? g.y_pred[meanIndex]?.[i] ?? null : null }))
    : [];
  return (
    <Panel
      className="mt-6"
      title={`${gu}: 시험 구간의 예측과 실측`}
      description="3단계 지도에서 고른 구가 그대로 이어집니다. 예측 기준월의 24개월 뒤 변동률입니다."
      actions={
        <>
          <Select id="pred-model" label="비교할 모델" value={String(si)} onValueChange={(v) => setSeries(v)} options={options} className="w-56" />
          <div className="self-end">
            <DownloadCsv rows={rows.map((r) => ({ gu, model: options[si]?.label, ...r }))} filename={`predictions_${gu}_${bundle.run.run_id}.csv`} label="CSV" />
          </div>
        </>
      }
    >
      {rows.length ? (
        <ChartBlock
          title="실측 변동률과 과거 시험 예측"
          legend={
            <Legend
              items={[
                { label: "실측", color: t.ink },
                { label: options[si]?.label ?? "예측", color: t.series[0], kind: "dash" },
                { label: "과거 평균 기준선", color: t.neutral, kind: "dash" },
              ]}
            />
          }
        >
          <TimeSeriesChart
            data={rows}
            series={[
              { key: "y_true", label: "실측", color: t.ink },
              { key: "y_pred", label: options[si]?.label ?? "예측", color: t.series[0], dash: true },
              { key: "y_mean", label: "과거 평균", color: t.neutral, dash: true },
            ]}
            refY={0}
            yUnit="%"
            height={260}
            ariaLabel={`${gu} 시험 구간 실측과 예측`}
          />
        </ChartBlock>
      ) : (
        <p className="text-sm text-muted">선택한 구에 평가 가능한 시험 예측이 없습니다.</p>
      )}
    </Panel>
  );
}

/* ---------------- auxiliary: Y1 = B1 + YouTube comment index ---------------- */

function YoutubeExperimentPanel() {
  const { bundle } = useWorkbench();
  const aux = bundle.youtube_aux;
  const exps = aux?.experiments ?? [];
  const [raw, setRaw] = useParam("yh");
  if (!exps.length) return null;
  const tab = exps.some((e) => String(e.horizon_months) === raw) ? (raw as string) : String(exps[0].horizon_months);
  return (
    <section className="mt-10" aria-labelledby="y1-title">
      <h2 id="y1-title" className="flex flex-wrap items-center gap-2 text-xl font-semibold tracking-[-0.015em] text-ink">
        보조 실험 Y1 = B1 + 댓글 지수 <Badge tone="caution">미검증 대리 지표</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        사전 설정대로 2020-01 이후 예측 기준월, 공표 지연 1개월, 시험 시작 2023-07로 고정했습니다. Y1은 B1에 댓글 지수·사용 댓글 수·관측 여부만 더했고, 같은 구·월 정답으로
        평가했습니다. 오차 차이는 Y1 − B1이며 음수면 Y1이 낫습니다.
      </p>
      <Caveat className="mt-4">{aux?.notice}</Caveat>
      <Tabs value={tab} onValueChange={(v) => setRaw(v === String(exps[0].horizon_months) ? null : v)} className="mt-4">
        <TabsList aria-label="예측 기간">
          {exps.map((e) => (
            <TabsTrigger key={e.horizon_months} value={String(e.horizon_months)}>
              {e.horizon_months}개월 예측
            </TabsTrigger>
          ))}
        </TabsList>
        {exps.map((e) => (
          <TabsContent key={e.horizon_months} value={String(e.horizon_months)}>
            <YoutubeExperiment exp={e} />
          </TabsContent>
        ))}
      </Tabs>
    </section>
  );
}

function YoutubeExperiment({ exp }: { exp: YoutubeAuxExperiment }) {
  const metrics = exp.metrics ?? [];
  const models = exp.comparison?.models ?? [];
  const base = metrics.find((m) => m.model === MEAN_BASELINE);
  const first = metrics[0];
  const blocks = models[0]?.effective_nonoverlap_blocks;
  const rows = MODELS.map((model) => {
    const b1 = metrics.find((m) => m.model === model && m.feature_group === "B1");
    const y1 = metrics.find((m) => m.model === model && m.feature_group === "Y1");
    const c = models.find((m) => m.model === model);
    return { model, b1: b1?.mae_pp ?? null, y1: y1?.mae_pp ?? null, diff: c?.mean_error_difference_pp ?? null, c };
  });
  const beatBase = metrics.filter((m) => m.feature_group !== "baseline" && base && m.mae_pp < base.mae_pp);
  return (
    <div className="grid gap-6">
      <Panel
        title={`B1 vs Y1 MAE (%p) · ${exp.horizon_months}개월`}
        description={first ? `시험 ${monthLabel(first.test_start ?? "")}–${monthLabel(first.test_end ?? "")} (${exp.test_months}개월) · ${fmt.int(first.n_test)}행 · 학습 ${exp.train_months}개월` : undefined}
      >
        <DataTable
          caption={`${exp.horizon_months}개월 B1 vs Y1`}
          rows={[
            ...rows.map((r) => ({ 모델: r.model, B1: r.b1, Y1: r.y1, 차이: r.diff })),
            { 모델: `${MEAN_BASELINE} (기준선)`, B1: base?.mae_pp ?? null, Y1: null, 차이: null },
          ]}
          columns={[
            { key: "모델", label: "모델", className: "whitespace-nowrap" },
            { key: "B1", label: "B1", align: "right", render: (r) => fmt.d3(r.B1 as number) },
            { key: "Y1", label: "Y1", align: "right", render: (r) => fmt.d3(r.Y1 as number) },
            { key: "차이", label: "Y1 − B1", align: "right", render: (r) => fmt.pp3(r.차이 as number) },
          ]}
          highlight={(r) => String(r["모델"]).startsWith(MEAN_BASELINE)}
        />
        <p className="mt-3 text-sm text-ink-2">
          과거 평균 기준선 MAE {fmt.d3(base?.mae_pp)}%p.{" "}
          {beatBase.length
            ? `기준선보다 낮은 설정: ${beatBase.map((m) => `${m.feature_group} ${m.model}`).join(", ")}.`
            : "어떤 모델·변수군도 기준선보다 낮지 않았습니다."}
        </p>
      </Panel>
      <Panel title="Y1 − B1 오차 차이와 95% 블록 구간" description={`월 안의 모든 구를 함께 유지한 ${models[0]?.block_months ?? "?"}개월 이동 블록 재표집 · 유효 블록 ${blocks ?? "?"}개`}>
        <IntervalPlot
          ariaLabel={`${exp.horizon_months}개월 Y1 − B1 오차 차이`}
          negativeLabel="Y1이 나음"
          positiveLabel="B1이 나음"
          digits={3}
          rows={models.map((m) => ({
            label: m.model,
            sub: `${fmt.int(m.paired_rows)}행 · ${m.months}개월`,
            value: m.mean_error_difference_pp,
            ci: m.ci_95,
            pending: ciPendingText(m),
          }))}
        />
        <p className="mt-3 text-sm text-ink-2">
          {models.every((m) => m.ci_95)
            ? models.every((m) => m.ci_95 && m.ci_95[0] <= 0 && m.ci_95[1] >= 0)
              ? "세 모델 모두 구간이 0을 포함해 댓글 지수의 개선 근거가 없습니다."
              : "일부 모델의 구간이 0을 포함하지 않습니다. 결과 문서의 해석을 함께 확인하세요."
            : `유효 비중첩 블록이 ${blocks ?? "?"}개(< 5)라 사전 설정대로 신뢰구간을 만들지 않았습니다. 점추정만으로 개선을 주장하지 않습니다.`}
        </p>
      </Panel>
    </div>
  );
}

/* ---------------- exploratory: news measured by the Korean classifier ---------------- */

const NC_VIEWS = [
  { value: "b0", label: "B0 대비" },
  { value: "lexicon", label: "기존 사전 대비" },
  { value: "mean", label: "과거 평균 대비" },
];

function toneFor(ci: [number, number] | null | undefined): "emphasis" | "worse" | "default" {
  return ciBelowZero(ci) ? "emphasis" : ciAboveZero(ci) ? "worse" : "default";
}

function ClassifierModelPanel({ months }: { months: number }) {
  const { bundle } = useWorkbench();
  const t = useChartTheme();
  const [raw, setRaw] = useParam("nc");
  const [rawMeasure, setRawMeasure] = useParam("nm");
  const runs = newsMeasureRuns(bundle, months);
  if (runs.length === 0) return null;
  const run = runs.find((r) => r.key === rawMeasure) ?? runs[0];
  const measureOptions = runs.map((r) => ({ value: r.key, label: r.label }));
  const view = NC_VIEWS.some((v) => v.value === raw) ? (raw as string) : "b0";
  const rows = view === "b0" ? run.vsB0 : view === "lexicon" ? run.vsLexicon : run.vsMean;
  const order = (c: Comparison) => GROUPS.indexOf(c.feature_group) * 10 + MODELS.indexOf(c.model);
  const sorted = [...rows].sort((a, b) => order(a) - order(b));
  const reference = view === "b0" ? "같은 모델 B0" : view === "lexicon" ? "같은 모델·변수군의 기존 사전 지수" : "과거 평균 기준선";
  const hasCi = run.vsB0.some((c) => c.ci_95);
  const blocks = run.vsB0[0]?.effective_nonoverlap_blocks;
  const b1 = (m: string) => pick(run.vsB0, m, "B1");
  const lexRf1 = pick(run.vsLexicon, "랜덤포레스트", "B1");
  const lexRf2 = pick(run.vsLexicon, "랜덤포레스트", "B2");
  const meanLin = pick(run.vsMean, "선형회귀", "B1")?.ci_95 && ciBelowZero(pick(run.vsMean, "선형회귀", "B1")?.ci_95) ? pick(run.vsMean, "선형회귀", "B1") : pick(run.vsMean, "선형회귀", "B2");
  const meanLinB0 = meanLin ? pick(run.vsB0, meanLin.model, meanLin.feature_group) : undefined;
  const meanTrees = run.vsMean.filter((c) => c.feature_group !== "baseline" && c.model !== "선형회귀" && (c.feature_group === "B1" || c.feature_group === "B2"));
  const meanTreesWorse = meanTrees.length > 0 && meanTrees.every((c) => ciAboveZero(c.ci_95));
  const newsAllZero = run.vsB0.filter((c) => c.feature_group === "B1").every((c) => ciIncludesZero(c.ci_95));
  const cell = (c?: Comparison) => (c ? `${fmt.pp3(c.mean_error_difference_pp)} ${fmt.ci(c.ci_95, 3)}` : "—");
  const source = `연구 결과 문서 · ${run.label} 지수`;
  const unvalidated = "탐색적 · 미검증";

  return (
    <section className="mt-10" aria-labelledby="nc-model-title">
      <h2 id="nc-model-title" className="flex flex-wrap items-center gap-2 text-xl font-semibold tracking-[-0.015em] text-ink">
        뉴스 측정을 바꾸면: {run.label} 지수 · {months}개월 <Badge tone="caution">{unvalidated}</Badge>
      </h2>
      <p className="mt-1 max-w-[72ch] text-sm text-ink-2">
        B1·B2의 뉴스 방향 지수만 {run.label} 지수로 바꾸고 나머지는 그대로 두었습니다. 뉴스를 쓰지 않는 기준선·S0·B0와 평가 행({fmt.int(run.n_test)}행)은 기존 실행과 같습니다. 음수면 새
        지수 쪽 오차가 작습니다.
      </p>
      {measureOptions.length > 1 && (
        <div className="mt-3">
          <Segmented label="새 뉴스 지수" value={run.key} onValueChange={(v) => setRawMeasure(v === "classifier" ? null : v)} options={measureOptions} className="w-full sm:w-[22rem]" />
        </div>
      )}

      {hasCi && newsAllZero && b1("선형회귀") ? (
        <div className="mt-4">
          <Takeaways
            items={[
              {
                figure: "뉴스 이득 확인 안 됨",
                text: `새 B1 − B0: 선형회귀 ${cell(b1("선형회귀"))}, 랜덤포레스트 ${cell(b1("랜덤포레스트"))}, XGBoost ${cell(b1("XGBoost"))}. 모두 구간이 0을 포함합니다.`,
                source,
              },
              ...(lexRf1 && ciAboveZero(lexRf1.ci_95)
                ? [
                    {
                      figure: `랜덤포레스트 ${fmt.pp3(lexRf1.mean_error_difference_pp)}`,
                      text: `새 지수에서 오히려 유의하게 나빠졌습니다. 새 B1 − 기존 B1 ${fmt.ci(lexRf1.ci_95, 3)}, 새 B2 − 기존 B2 ${cell(lexRf2)}.`,
                      source,
                    },
                  ]
                : [
                    {
                      figure: "기존 사전과 차이 없음",
                      text: `새 − 기존 사전 (B1): 선형회귀 ${cell(pick(run.vsLexicon, "선형회귀", "B1"))}, 랜덤포레스트 ${cell(lexRf1)}, XGBoost ${cell(pick(run.vsLexicon, "XGBoost", "B1"))}.`,
                      source,
                    },
                  ]),
              ...(meanLin && ciBelowZero(meanLin.ci_95)
                ? [
                    {
                      figure: `새 ${meanLin.feature_group} 선형 ${fmt.pp3(meanLin.mean_error_difference_pp)}`,
                      text: `과거 평균보다는 구간 ${fmt.ci(meanLin.ci_95, 3)}로 유의하게 낮지만, 같은 모델 B0와의 차이가 ${meanLinB0 ? `${fmt.ci(meanLinB0.ci_95, 3)}로 ` : ""}유의하지 않아 뉴스 효과로 해석하지 않습니다.`,
                      source,
                    },
                  ]
                : []),
              ...(meanTreesWorse
                ? [
                    {
                      figure: "트리 모델은 과거 평균보다 나쁨",
                      text: `B1·B2 트리 모델의 과거 평균 대비 차이는 ${fmt.pp3(Math.min(...meanTrees.map((c) => c.mean_error_difference_pp)))} ~ ${fmt.pp3(Math.max(...meanTrees.map((c) => c.mean_error_difference_pp)))}이고 구간이 모두 0보다 큽니다.`,
                      source,
                    },
                  ]
                : []),
            ]}
          />
        </div>
      ) : (
        <Caveat className="mt-4" tone="info">
          {months}개월 시험은 비중첩 블록이 {blocks ?? "?"}개라 모든 비교의 신뢰구간을 보류했습니다. 점추정의 방향도 모델마다 엇갈려 측정 변경의 효과를 말하지 않습니다.
        </Caveat>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <Panel
          title="오차 차이와 95% 블록 구간"
          description={`비교 대상: ${reference}.`}
          actions={<Segmented label="새 지수의 비교 대상" value={view} onValueChange={(v) => setRaw(v === "b0" ? null : v)} options={NC_VIEWS} className="w-full sm:w-[26rem]" />}
        >
          <Legend
            items={[
              { label: "구간 전체가 0 미만 (새 지수 쪽이 나음)", color: t.series[0], kind: "box" },
              { label: "구간 전체가 0 초과 (비교 대상이 나음)", color: t.series[1], kind: "box" },
            ]}
          />
          <div className="mt-3">
            <IntervalPlot
              ariaLabel={`${months}개월 ${run.label} 지수의 ${reference} 대비 오차 차이`}
              negativeLabel="새 지수 쪽이 나음"
              positiveLabel="비교 대상이 나음"
              digits={3}
              rows={sorted.map((c) => ({
                label: `${c.feature_group} ${c.model}`,
                sub: `vs ${c.reference_group ?? reference} · ${c.months}개월`,
                value: c.mean_error_difference_pp,
                ci: c.ci_95 ?? null,
                pending: ciPendingText(c),
                tone: toneFor(c.ci_95),
              }))}
            />
          </div>
        </Panel>
        <Panel title={`B1·B2 MAE: 기존 사전 → ${run.label} (%p)`} description={`시험 ${monthLabel(run.test_start)}–${monthLabel(run.test_end)} · ${fmt.int(run.n_test)}행`}>
          <DataTable
            caption="뉴스 측정별 MAE"
            rows={[...run.newsMae]
              .sort((a, b) => GROUPS.indexOf(a.feature_group) * 10 + MODELS.indexOf(a.model) - (GROUPS.indexOf(b.feature_group) * 10 + MODELS.indexOf(b.model)))
              .map((r) => ({ 설정: `${r.feature_group} ${r.model}`, 사전: r.lexicon, 새지수: r.alt, 차이: r.alt - r.lexicon }))}
            columns={[
              { key: "설정", label: "설정", className: "whitespace-nowrap" },
              { key: "사전", label: "기존 사전", align: "right", render: (r) => fmt.d3(r["사전"] as number) },
              { key: "새지수", label: run.label, align: "right", render: (r) => fmt.d3(r["새지수"] as number) },
              { key: "차이", label: "차이", align: "right", render: (r) => fmt.signed2(r["차이"] as number) },
            ]}
          />
          <p className="mt-3 text-xs text-muted">MAE 차이는 행 단위 단순 차이이고, 왼쪽 구간 그림은 월을 같은 가중치로 둔 paired 차이라 값이 다를 수 있습니다.</p>
        </Panel>
      </div>
      <p className="mt-3 text-xs text-muted">{bundle.news_classifier?.notice}</p>
    </section>
  );
}

function HistoryExtensionPanel({ ext }: { ext: HistoryExtension }) {
  const h = historyExtensionSummary(ext);
  const order = (c: Comparison) => GROUPS.indexOf(c.feature_group) * 10 + MODELS.indexOf(c.model);
  const models = (rows: Comparison[]) => rows.filter((c) => c.feature_group !== "baseline").sort((a, b) => order(a) - order(b));
  const tone = (c: Comparison) => (ciBelowZero(c.ci_95) ? ("emphasis" as const) : ciAboveZero(c.ci_95) ? ("worse" as const) : ("muted" as const));
  const diffRows = [...ext.holdout.h6_extended_minus_base2014]
    .filter((c) => c.model !== "직전 변동률 지속")
    .sort((a, b) => (a.feature_group === "baseline" ? -1 : b.feature_group === "baseline" ? 1 : order(a) - order(b)));
  const row = (c: Comparison, label = comparisonLabel(c)) => ({
    label,
    sub: `${fmt.int(c.paired_rows)}행 · 블록 ${c.effective_nonoverlap_blocks}개`,
    value: c.mean_error_difference_pp,
    ci: c.ci_95 ?? null,
    pending: ciPendingText(c),
    tone: tone(c),
  });
  return (
    <Panel
      className="mt-6"
      title={
        <>
          학습 이력 확장 (2011~, <Term id="exploratory">탐색적</Term>)
        </>
      }
      description={`국토부 CSV로 학습 패널을 ${monthLabel(h.panelStart)}부터 늘려 6개월 예측을 다시 계산했습니다. 같은 모델·같은 과거 평균 기준선이며, 뉴스 자료가 없는 기간이라 기준선·S0·B0만 평가했습니다.`}
    >
      <Takeaways
        items={[
          {
            figure: `B0 트리 ${fmt.pp2(h.primaryB0Rf?.mean_error_difference_pp)} / ${fmt.pp2(h.primaryB0Xgb?.mean_error_difference_pp)}`,
            text: `기준월 ${monthLabel(h.originFirst ?? "")}~${monthLabel(h.originLast ?? "")}의 시험(반복 검증 ${h.folds}회, 블록 ${h.blocks}개)에서 B0 랜덤포레스트 ${fmt.ci(h.primaryB0Rf?.ci_95)}, XGBoost ${fmt.ci(h.primaryB0Xgb?.ci_95)}로 과거 평균보다 유의하게 나았습니다. 이 기간은 모델 선택에 쓰지 않았습니다.`,
            source: "학습 이력 확장 · 반복 검증",
          },
          {
            figure: `S0 트리 ${fmt.pp2(h.primaryS0Rf?.mean_error_difference_pp)} / ${fmt.pp2(h.primaryS0Xgb?.mean_error_difference_pp)}`,
            text: `같은 반복 검증에서 S0 트리 모델은 구간이 0을 ${h.primaryS0TreesIncludeZero ? "포함해 차이가 확인되지 않았고" : "벗어났고"}, S0 선형회귀는 ${fmt.pp2(h.primaryS0Linear?.mean_error_difference_pp)} ${fmt.ci(h.primaryS0Linear?.ci_95)}로 더 나빴습니다.`,
            source: "학습 이력 확장 · 반복 검증",
          },
          {
            figure: h.holdoutNoModelExcludesZero ? "2022+ 시험: 구간이 0 포함" : "2022+ 시험",
            text: `2022년 이후 시험에서는 S0 랜덤포레스트 ${fmt.pp2(h.holdoutS0Rf?.mean_error_difference_pp)} ${fmt.ci(h.holdoutS0Rf?.ci_95)}, S0 XGBoost ${fmt.pp2(h.holdoutS0Xgb?.mean_error_difference_pp)} ${fmt.ci(h.holdoutS0Xgb?.ci_95)}로 ${h.holdoutNoModelExcludesZero ? "어느 모델도 과거 평균과 구분되지 않았습니다. 2014년부터 학습한 6개월 S0 결과는 견고하지 않았습니다" : "결과를 다시 확인해야 합니다"}.`,
            source: "학습 이력 확장 · 2022+ 시험 (탐색적)",
          },
          {
            figure: `과거 평균 자체가 ${fmt.pp2(h.holdoutMeanShift?.mean_error_difference_pp)}`,
            text: `학습 이력이 길어지면 기준선도 달라집니다. 2022+에서 과거 평균은 ${fmt.ci(h.holdoutMeanShift?.ci_95)}로 좋아졌지만, 반복 검증의 같은 ${h.trainingFolds}회 비교에서는 ${fmt.pp2(h.trainingMeanShift?.mean_error_difference_pp)} ${fmt.ci(h.trainingMeanShift?.ci_95)}로 나빠졌습니다.`,
            source: "학습 이력 확장 · 2014 시작 대비",
          },
        ]}
      />

      <h3 className="mt-6 text-sm font-semibold text-ink">반복 검증: 모델 − 과거 평균 (기준월 {monthLabel(h.originFirst ?? "")}~{monthLabel(h.originLast ?? "")}, 6개월 예측)</h3>
      <p className="mt-1 text-xs text-muted">음수면 과거 평균보다 오차가 작습니다. 강조한 행 중 구간 전체가 0 미만이면 모델이 나은 것이고, 0 초과이면 과거 평균이 나은 것입니다. 회색은 구간이 0을 포함합니다.</p>
      <div className="mt-3">
        <IntervalPlot
          ariaLabel="학습 이력 2011년 시작, 반복 검증의 모델별 과거 평균 대비 오차 차이"
          negativeLabel="모델이 나음"
          positiveLabel="과거 평균이 나음"
          rows={models(ext.primary.vs_mean_baseline).map((c) => row(c))}
        />
      </div>

      <h3 className="mt-6 text-sm font-semibold text-ink">2022+ 시험: 모델 − 과거 평균 (2011년부터 학습)</h3>
      <p className="mt-1 text-xs text-muted">이미 확인한 기간이라 탐색적입니다. 12개월 예측은 블록이 {h.h12Blocks}개라 구간을 만들지 않았습니다.</p>
      <div className="mt-3">
        <IntervalPlot
          ariaLabel="학습 이력 2011년 시작, 2022년 이후 시험의 모델별 과거 평균 대비 오차 차이"
          negativeLabel="모델이 나음"
          positiveLabel="과거 평균이 나음"
          rows={models(ext.holdout.h6_vs_mean).map((c) => row(c))}
        />
      </div>

      <h3 className="mt-6 text-sm font-semibold text-ink">같은 모델, 2011년 시작 − 2014년 시작 (2022+ 시험)</h3>
      <p className="mt-1 text-xs text-muted">음수면 학습 이력을 늘린 쪽의 오차가 작습니다. 기준선과 모델이 모두 학습 창에 따라 달라집니다.</p>
      <div className="mt-3">
        <IntervalPlot
          ariaLabel="같은 모델의 2011년 시작과 2014년 시작 학습의 오차 차이"
          negativeLabel="2011 시작이 나음"
          positiveLabel="2014 시작이 나음"
          rows={diffRows.map((c) => row(c, c.feature_group === "baseline" ? c.model : comparisonLabel(c)))}
        />
      </div>

      <Caveat className="mt-6" title="읽는 법">
        {ext.notice} 2022년 이후에는 금리 급등으로 시장 국면이 바뀌어, 2022년 이전 반복 검증의 B0 트리 이득이 그대로 이어지지 않았습니다. 이 단계는 뉴스 변수를 평가하지 않았으므로 뉴스 결론은 바뀌지 않습니다.
      </Caveat>
    </Panel>
  );
}
