import { Check, Minus, X } from "lucide-react";
import type { ReactNode } from "react";
import { HBarChart, ScatterPlot } from "@/components/charts";
import { Caveat, ChartBlock, DataTable, Legend, Panel, Takeaways } from "@/components/common";
import { IntervalPlot } from "@/components/IntervalPlot";
import { ReadingGuide, Term } from "@/components/easy";
import { StepHeader } from "@/components/Shell";
import { Disclosure } from "@/components/ui/disclosure";
import { useChartTheme } from "@/lib/chartTheme";
import { useWorkbench } from "@/lib/context";
import { FEATURE_LABELS, type HorizonRq1 } from "@/lib/data";
import { ciIncludesZero, ciPendingText } from "@/lib/derived";
import { fmt } from "@/lib/format";
import { cn } from "@/lib/utils";
import { EventStudyPanel, SeoulTimeSeriesPanel } from "@/sections/PlanExtras";

type Verdict = "pass" | "fail" | "na";

function CriterionRow({ label, value, verdict, note }: { label: ReactNode; value: string; verdict: Verdict; note: string }) {
  const Icon = verdict === "pass" ? Check : verdict === "fail" ? X : Minus;
  return (
    <li className="flex gap-3 border-b border-line py-3 last:border-0">
      <span
        className={cn(
          "mt-0.5 grid size-6 shrink-0 place-items-center rounded-sm",
          verdict === "pass" ? "bg-accent-soft text-accent" : verdict === "fail" ? "bg-caution-bg text-caution" : "bg-surface-2 text-muted",
        )}
        aria-hidden
      >
        <Icon className="size-3.5" strokeWidth={3} />
      </span>
      <div className="min-w-0">
        <p className="text-sm font-semibold text-ink">
          {label} <span className="tnum font-normal text-ink-2">· {value}</span>
          <span className="sr-only">{verdict === "pass" ? " 충족" : verdict === "fail" ? " 미충족" : " 해당 없음"}</span>
        </p>
        <p className="text-sm text-ink-2">{note}</p>
      </div>
    </li>
  );
}

function rq1Tone(ci: [number, number] | null | undefined): "emphasis" | "default" {
  return ci && !ciIncludesZero(ci) ? "emphasis" : "default";
}

function rq1Row(measure: string, r: HorizonRq1) {
  return {
    label: `${measure} · ${r.horizon_months}개월`,
    sub: `탐색 · 양 ${r.positive_months} / 음 ${r.negative_months}개월 · 블록 ${r.effective_nonoverlap_blocks}개`,
    value: r.difference_pp,
    ci: r.block_ci_95,
    pending: r.block_ci_95 ? null : ciPendingText({ ci_95: null, effective_nonoverlap_blocks: r.effective_nonoverlap_blocks }),
    tone: rq1Tone(r.block_ci_95),
  };
}

export function Step5Rq1() {
  const { bundle } = useWorkbench();
  const t = useChartTheme();
  const h = bundle.research.news_hypothesis;
  const rate = bundle.research.diagnostics.structural_rate_contrast;
  const lr = bundle.research.diagnostics.linear_regression;
  const blockZero = ciIncludesZero(h.block_ci_95);
  const qq = (group: string) =>
    h.qq_points.filter((p) => p.group === group).map((p) => ({ x: p.theoretical, y: p.observed_return_pct }));
  const coef = [...lr.coefficients]
    .sort((a, b) => b.coefficient_pp_per_sd - a.coefficient_pp_per_sd)
    .map((c) => ({ ...c, label: FEATURE_LABELS[c.feature] ?? c.feature }));
  const resid = lr.residual_diagnostics;
  const horizonRuns = (bundle.horizons?.horizons ?? []).filter((r) => r.rq1).sort((a, b) => a.horizon_months - b.horizon_months);
  const classifierRuns = (bundle.news_classifier?.horizons ?? []).filter((r) => r.rq1).sort((a, b) => a.horizon_months - b.horizon_months);
  const c6 = classifierRuns.find((r) => r.horizon_months === 6);
  const jRuns = (["J1", "J2"] as const).map((k) => ({
    key: k,
    label: k === "J1" ? "넓힌 검색어 제목 지수" : "넓힌 검색어 본문 지수",
    runs: (bundle.appendix_j?.results[k].horizons ?? []).filter((r) => r.rq1).sort((a, b) => a.horizon_months - b.horizon_months),
  }));
  const j6 = jRuns.map((j) => ({ ...j, six: j.runs.find((r) => r.horizon_months === 6) })).filter((j) => j.six);
  const jReproduced = j6.filter((j) => !ciIncludesZero(j.six!.rq1.block_ci_95));
  const jAny = jRuns.some((j) => j.runs.length > 0);
  const c6Reverse = !!c6 && !ciIncludesZero(c6.rq1.block_ci_95);

  return (
    <>
      <StepHeader n={5} />
      <Takeaways
        items={[
          {
            figure: `${fmt.pct2(h.positive_mean_pct)} vs ${fmt.pct2(h.negative_mean_pct)}`,
            text: `방향 지수가 양(+)인 ${h.positive_months}개월과 음(−)인 ${h.negative_months}개월의 이후 24개월 서울 평균 변동률입니다. 오히려 음의 달이 더 올랐습니다.`,
            source: "연구 진단 · RQ1 검정",
          },
          {
            figure: `${fmt.pp2(h.difference_pp)} · d = ${fmt.d2(h.cohens_d)}`,
            text: (
              <>
                평균 차이(양 − 음, <Term id="pp">%p</Term>)와 <Term id="cohensD" />. 크기만 보면 기획안의 d ≥ 0.2를 넘습니다.
              </>
            ),
            source: "연구 진단 · RQ1 검정",
          },
          {
            figure: `p = ${fmt.d3(h.welch_p_naive)}`,
            text: (
              <>
                <Term id="welch">Welch 검정</Term>의 단순 <Term id="pValue">p값</Term>과 24개월 <Term id="blockBootstrap">블록</Term> <Term id="ci">95% 구간</Term> {fmt.ci(h.block_ci_95)}. 구간이 0을{" "}
                {blockZero ? "포함합니다" : "포함하지 않습니다"}.
              </>
            ),
            source: "연구 진단 · RQ1 검정",
          },
          {
            figure: "H1 지지 근거 없음",
            text: `유효 비중첩 블록이 ${h.effective_nonoverlap_blocks}개뿐이고 방향 측정 오차도 커서 관계의 방향·유의성·인과를 결론내리지 않습니다.${c6 && c6Reverse ? ` 분류 모델 지수의 6개월에만 역방향 탐색 신호(${fmt.pp2(c6.rq1.difference_pp)} ${fmt.ci(c6.rq1.block_ci_95)})가 있었지만,${j6.length ? ` 검색어를 넓힌 6개월 지수에서는 ${j6.map((j) => `${j.label} ${fmt.pp2(j.six!.rq1.difference_pp)} ${fmt.ci(j.six!.rq1.block_ci_95)}`).join(", ")}로 ${jReproduced.length === j6.length ? "모두 구간이 0을 포함하지 않았습니다" : jReproduced.length ? `${jReproduced.map((j) => j.label).join("·")}만 구간이 0을 포함하지 않았습니다` : "모두 구간이 0을 포함해 재현되지 않았습니다"}.` : " 재검증 대상입니다."}` : ""}`,
            source: "연구 결과 문서",
          },
        ]}
      />

      <div className="mt-8 grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <Panel title="평균 차이와 두 가지 95% 구간" description="점은 양(+) 집단 평균 − 음(−) 집단 평균. 0의 왼쪽이면 비관적 달의 이후 상승이 더 컸다는 뜻입니다.">
          <ReadingGuide
            className="mb-3"
            items={[
              "점 = ‘오른다’ 쪽 달의 평균 − ‘내린다’ 쪽 달의 평균(%p)입니다. 두 줄의 점 위치는 같고, 구간(가로선) 폭만 다릅니다.",
              <>가로선 = 95% 구간입니다. 가로선이 세로 0선을 가로지르면(0을 포함하면) ‘두 무리가 다르다’고 말할 근거가 없습니다.</>,
              "위 줄(Welch)은 매달을 독립으로 봐서 좁게 나옵니다. 판정은 기간이 겹치는 것을 반영한 아래 줄(블록 구간)로 합니다.",
            ]}
          />
          <IntervalPlot
            ariaLabel={`평균 차이 ${h.difference_pp.toFixed(2)}%p, Welch 단순 구간 ${fmt.ci(h.welch_ci_95_naive)}, 블록 구간 ${fmt.ci(h.block_ci_95)}`}
            negativeLabel="음(−) 달이 더 상승"
            positiveLabel="양(+) 달이 더 상승"
            rows={[
              { label: "Welch 단순 구간", sub: "월 독립 가정", value: h.difference_pp, ci: h.welch_ci_95_naive },
              {
                label: "24개월 월 블록 구간",
                sub: `블록 ${h.effective_nonoverlap_blocks}개 · ${fmt.int(h.valid_bootstrap_draws)}회`,
                value: h.difference_pp,
                ci: h.block_ci_95,
                pending: h.block_ci_95 ? null : "신뢰구간 보류",
              },
            ]}
          />
          <p className="mt-3 text-xs text-muted">{h.note}</p>
        </Panel>
        <Panel title="기획안 판단 기준과 대조">
          <ul>
            <CriterionRow label={<>유의수준 α = 0.05 (<Term id="pValue">p값</Term> 기준)</>} value={`Welch p = ${fmt.d3(h.welch_p_naive)}`} verdict={h.welch_p_naive < 0.05 ? "pass" : "fail"} note="단순 p값도 기준을 넘지 못했습니다." />
            <CriterionRow label="효과크기 |d| ≥ 0.2" value={`d = ${fmt.d2(h.cohens_d)}`} verdict={Math.abs(h.cohens_d ?? 0) >= 0.2 ? "pass" : "fail"} note="크기는 기준 이상이지만 방향이 가설의 직관(낙관 → 상승)과 반대입니다." />
            <CriterionRow label="95% 구간이 0 제외" value={fmt.ci(h.block_ci_95)} verdict={blockZero ? "fail" : "pass"} note="시계열 의존성을 반영한 블록 구간이 0을 포함합니다." />
          </ul>
          <p className="mt-4">
            <span className="seal-inline text-base!">판정: 두 집단이 다르다는 H1을 지지할 근거가 없습니다.</span>
          </p>
        </Panel>
      </div>

      {(horizonRuns.length > 0 || classifierRuns.length > 0 || jAny) && (
        <Panel
          className="mt-6"
          title={
            <>
              예측 기간과 측정을 바꿔도 같은가? (<Term id="exploratory">탐색적</Term>)
            </>
          }
          description="같은 분류 규칙(지수 > 0이면 양, < 0이면 음)으로 이후 6·12·24개월 변동률을 비교했습니다. 블록 길이는 예측 기간과 같습니다. 강조한 행은 구간이 0을 포함하지 않습니다."
        >
          <ReadingGuide
            className="mb-3"
            items={[
              "한 줄 = 뉴스 측정 방법 × 예측 기간 하나입니다. 읽는 법은 위 그림과 같습니다.",
              "강조된(색 띠가 깔린) 줄만 구간이 0을 포함하지 않습니다. 여러 줄 중 한두 줄만 강조되면 우연일 수도 있어 결론으로 쓰지 않습니다.",
              <>
                빈 점은 겹치지 않는 조각이 5개 미만이라 <Term id="ciWithheld">구간을 보류</Term>하고 점추정만 보여 준 줄입니다.
              </>,
            ]}
          />
          <IntervalPlot
            ariaLabel="예측 기간과 뉴스 측정별 RQ1 평균 차이와 블록 구간"
            negativeLabel="음(−) 달이 더 상승"
            positiveLabel="양(+) 달이 더 상승"
            rows={[
              {
                label: "사전 지수 · 24개월",
                sub: `주 결과 · 양 ${h.positive_months} / 음 ${h.negative_months}개월 · 블록 ${h.effective_nonoverlap_blocks}개`,
                value: h.difference_pp,
                ci: h.block_ci_95,
                pending: h.block_ci_95 ? null : "신뢰구간 보류",
                tone: rq1Tone(h.block_ci_95),
              },
              ...horizonRuns.map((r) => rq1Row("사전 지수", r.rq1)),
              ...classifierRuns.map((r) => rq1Row("분류 모델 지수", r.rq1)),
              ...jRuns.flatMap((j) => j.runs.map((r) => rq1Row(j.label, r.rq1))),
            ]}
          />
          <div className="mt-4 space-y-2 text-sm text-ink-2">
            <p>
              사전 지수는 6·12·24개월 모두 블록 구간이 0을 포함했습니다
              {horizonRuns.length ? ` (${horizonRuns.map((r) => `${r.horizon_months}개월 ${fmt.pp2(r.rq1.difference_pp)} ${fmt.ci(r.rq1.block_ci_95)}`).join(", ")})` : ""}.
            </p>
            {c6 && (
              <p>
                <strong className="text-ink">분류 모델 지수의 6개월</strong>은 차이 {fmt.pp2(c6.rq1.difference_pp)}, Cohen&apos;s d {fmt.d2(c6.rq1.cohens_d)}, 블록 구간{" "}
                {fmt.ci(c6.rq1.block_ci_95)}로 0을 포함하지 않았습니다. 낙관적 제목이 많던 달 뒤에 오히려 상승률이 낮았다는 <strong className="text-ink">역방향 연관</strong>
                입니다. 구간 상한이 0에 가깝고, 시험 기간을 본 뒤 측정을 바꾼 보정 없는 탐색이라 확증이 아니며 재검증이 필요합니다. 같은 지수의 12·24개월은 0을 포함했습니다.
              </p>
            )}
            {j6.length > 0 && (
              <p>
                <strong className="text-ink">검색어를 넓힌 6개월</strong>(부록 J)은 {j6.map((j) => `${j.label} 차이 ${fmt.pp2(j.six!.rq1.difference_pp)}, 블록 구간 ${fmt.ci(j.six!.rq1.block_ci_95)}`).join(" / ")}입니다.{" "}
                <strong className="text-ink">{jReproduced.length === j6.length ? "역방향 신호가 두 측정 모두에서 이어졌습니다" : jReproduced.length ? "역방향 신호가 한 측정에서만 이어졌습니다" : "분류 모델 지수의 역방향 신호는 재현되지 않았습니다"}</strong>.{" "}
                {jRuns.flatMap((j) => j.runs.filter((r) => r.horizon_months !== 6).map((r) => `${j.label} ${r.horizon_months}개월 ${fmt.pp2(r.rq1.difference_pp)} ${r.rq1.block_ci_95 ? fmt.ci(r.rq1.block_ci_95) : `(블록 ${r.rq1.effective_nonoverlap_blocks}개로 구간 보류)`}`)).join(", ")}.
                측정과 검색어에 따라 달라지는 신호라 견고하지 않으며, 모두 라벨 검증 전의 탐색 결과입니다.
              </p>
            )}
          </div>
          <p className="mt-2 text-xs text-muted">
            {bundle.horizons?.notice} {bundle.news_classifier?.notice}
          </p>
        </Panel>
      )}

      <SeoulTimeSeriesPanel />

      <EventStudyPanel />

      <div className="mt-10 grid gap-6 lg:grid-cols-2">
        <Panel>
          <ChartBlock
            title={
              <>
                정규성 점검: 집단별 <Term id="qq" />
              </>
            }
            howToRead={["점 하나 = 한 달입니다. 점들이 한 직선을 따라 늘어서면 종 모양(정규분포)에 가깝다는 뜻이고, 끝에서 크게 휘면 극단값이 있다는 뜻입니다."]}
            description={`Shapiro 단순 p값: 양 ${fmt.d3(h.shapiro_positive_p_naive)}, 음 ${fmt.d3(h.shapiro_negative_p_naive)}. 점이 직선에 가까울수록 정규분포에 가깝습니다.`}
            legend={
              <Legend
                items={[
                  { label: `양(+) ${h.positive_months}개월`, color: t.series[0], kind: "dot" },
                  { label: `음(−) ${h.negative_months}개월`, color: t.series[1], kind: "dot" },
                ]}
              />
            }
          >
            <ScatterPlot
              groups={[
                { name: "양(+)", color: t.series[0], points: qq("positive") },
                { name: "음(−)", color: t.series[1], points: qq("negative") },
              ]}
              xLabel="이론 분위수"
              yLabel="이후 24개월 변동률(%)"
              height={280}
              ariaLabel="양·음 집단의 Q-Q 그림"
            />
          </ChartBlock>
        </Panel>
        <Panel title="검정 가정과 보조 검정">
          <DataTable
            caption="RQ1 보조 검정"
            rows={[
              { 검정: "Levene 등분산", 값: fmt.d3(h.levene_p_naive), 해석: "등분산 가정이 약해 Welch 검정 사용" },
              { 검정: "Mann–Whitney U", 값: fmt.d3(h.mann_whitney_p_naive), 해석: "비모수 검정도 차이를 보이지 않음" },
              { 검정: "Shapiro (양)", 값: fmt.d3(h.shapiro_positive_p_naive), 해석: "정규성 기각 안 됨" },
              { 검정: "Shapiro (음)", 값: fmt.d3(h.shapiro_negative_p_naive), 해석: "정규성 기각 안 됨" },
            ]}
            columns={[
              { key: "검정", label: "검정" },
              { key: "값", label: "단순 p값", align: "right" },
              { key: "해석", label: "읽는 법" },
            ]}
          />
          <p className="mt-3 text-sm text-ink-2">
            분류 규칙: {h.threshold_rule === "positive > 0; negative < 0; zero excluded; fixed before outcome testing" ? "지수 > 0이면 양, < 0이면 음, 0은 제외. 결과 확인 전에 고정" : h.threshold_rule}. 단위는 달마다 서울 평균 1개 관측입니다.
          </p>
          <Disclosure title="별도 구조적 탐색: 저금리 vs 고금리 달" className="mt-4">
            <p className="text-sm text-ink-2">
              기준금리 {String(rate.low_rate.maximum_pct)}% 이하 {rate.low_rate.months}개월 평균 {fmt.pct2(rate.low_rate.mean)}, {String(rate.high_rate.minimum_pct)}% 이상{" "}
              {rate.high_rate.months}개월 평균 {fmt.pct2(rate.high_rate.mean)}. 차이 {fmt.pp2(rate.high_minus_low)}, Welch 단순 p = {fmt.d3(rate.welch.p_value_naive)}, Hedges g ={" "}
              {fmt.d2(rate.hedges_g)}.
            </p>
            <p className="mt-2 text-xs text-muted">{rate.note}</p>
          </Disclosure>
        </Panel>
      </div>

      <Panel
        className="mt-6"
        title={
          <>
            보조: 설명용 <Term id="linearRegression" /> (분석 영역 4)
          </>
        } description={`학습 표본 ${fmt.int(lr.rows)}행. 표준화 1단위(1 SD) 변화당 이후 24개월 변동률 %p. R² ${fmt.d3(lr.r_squared)}.`}>
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
          <ChartBlock
            title="표준화 계수 (%p / SD)"
            description="금리 변화(+)와 직전 12개월 변동률(−)의 계수가 컸습니다."
            footnote={lr.note}
            howToRead={[
              "막대 = 그 변수가 ‘보통 차이’(표준편차 1)만큼 클 때, 다른 변수가 같다면 이후 24개월 변동률이 몇 %p 다른지입니다.",
              "오른쪽(+)은 클수록 더 오른 경향, 왼쪽(−)은 덜 오른 경향입니다. 설명용 관계이며 원인이라는 뜻은 아닙니다.",
            ]}
          >
            <HBarChart
              data={coef}
              categoryKey="label"
              valueKey="coefficient_pp_per_sd"
              refX={0}
              colorFor={(r) => ((r.coefficient_pp_per_sd as number) >= 0 ? t.diverge.pos : t.diverge.neg)}
              valueFormatter={(v) => v.toFixed(2)}
              domain={[-10, 10]}
              ariaLabel="선형회귀 표준화 계수"
            />
          </ChartBlock>
          <div className="space-y-4">
            <DataTable
              caption="VIF"
              rows={lr.vif.map((v) => ({ 변수: FEATURE_LABELS[v.feature] ?? v.feature, VIF: v.vif }))}
              columns={[
                { key: "변수", label: "변수" },
                { key: "VIF", label: "VIF", align: "right" },
              ]}
              maxHeight={260}
            />
            <p className="text-sm text-ink-2">
              VIF 최대 {fmt.d2(Math.max(...lr.vif.map((v) => v.vif)))}로 다중공선성은 작습니다. 잔차는 정규성(Shapiro 단순 p {fmt.p(Number(resid.shapiro.p_value_naive))})과
              등분산(Breusch–Pagan 단순 p {fmt.p(Number(resid.breusch_pagan.p_value_naive))})을 만족하지 않고, 월평균 잔차의 1개월 자기상관이{" "}
              {fmt.d2(resid.monthly_mean_residual_acf[0]?.correlation)}로 높습니다.
            </p>
          </div>
        </div>
      </Panel>

      <Caveat className="mt-6" title="이 단계 결과를 읽는 법">
        방향 지수는 소형 사전으로 만든 미검증 대리값입니다. 표의 p값·구간은 탐색적 연관성이며 인과 효과나 검증된 감성 분류 성능이 아닙니다.
      </Caveat>
    </>
  );
}
