/**
 * Appendix J (broadened BigKinds query, title / body-excerpt classifier index) and
 * appendix L (per-district effects). Every number comes from bundle.appendix_j and
 * bundle.district_effects through lib/derived.ts; the wording only states what those
 * numbers show. Both blocks are exploratory and carry the same honest verdict:
 * statistically distinguishable small gains that do not survive the shuffled-news
 * check or the historical-mean comparison.
 */
import { useState } from "react";
import { Caveat, DataTable, Panel, Stat, Takeaways } from "@/components/common";
import { DistrictEffectLegend, DistrictEffectMap, excludesZero, withheld } from "@/components/DistrictEffectMap";
import { ReadingGuide, Term } from "@/components/easy";
import { IntervalPlot, type IntervalRow } from "@/components/IntervalPlot";
import { Badge } from "@/components/ui/badge";
import { Disclosure } from "@/components/ui/disclosure";
import { Segmented } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import { useWorkbench } from "@/lib/context";
import type { DistrictMeasureKey } from "@/lib/data";
import {
  appendixJSummary,
  ciAboveZero,
  ciBelowZero,
  DE_MEASURE_LABELS,
  DE_MEASURE_ORDER,
  DE_MODELS,
  districtEffectModel,
  districtEffectsSummary,
  J_HORIZONS,
} from "@/lib/derived";
import { fmt, monthLabel } from "@/lib/format";

const H2 = "flex flex-wrap items-center gap-2 text-xl font-semibold tracking-[-0.015em] text-ink";
const MODELS = ["선형회귀", "랜덤포레스트", "XGBoost"];
const toneOf = (ci: [number, number] | null | undefined) => (ciBelowZero(ci) ? ("emphasis" as const) : ciAboveZero(ci) ? ("worse" as const) : ("muted" as const));
const ciText = (ci: [number, number] | null | undefined, d = 2) => (ci ? fmt.ci(ci, d) : "구간 보류");

/* ================= Step 4: broadened query, title and body-excerpt index ================= */

export function AppendixJMeasurePanel() {
  const { bundle } = useWorkbench();
  const s = appendixJSummary(bundle.appendix_j);
  const j = bundle.appendix_j;
  if (!s || !j) return null;
  const bars = [
    { label: "기존 검색어", n: s.queryOriginal },
    { label: "넓힌 검색어", n: s.queryWide },
  ];
  const maxN = Math.max(...bars.map((b) => b.n));
  const j1 = j.index.J1;
  return (
    <section className="mt-10" aria-labelledby="appj-measure-title">
      <h2 id="appj-measure-title" className={H2}>
        검색어를 넓히고 본문 앞부분까지 읽기 <Badge tone="caution">탐색적 · 부록 J</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        기사가 적어서 뉴스 효과가 안 보였을 수 있다는 반론에 답하려고, 검색식에 ‘대출·규제·공급·청약’ 같은 단어를 더한 <Term id="broadQuery" />로 {s.months}개월치를 다시 내려받았습니다. 같은 한국어 분류 모델로 제목 전체(J1)와 본문 앞 {s.bodyChars}자(J2, <Term id="bodyExcerpt" />)를 각각 점수화해 월 지수를 만들었습니다.
      </p>
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <Stat label="기사 수 (기존 → 넓힘)" value={`${fmt.int(s.queryOriginal)} → ${fmt.int(s.queryWide)}건`} note={`${fmt.d2(s.wideRatio)}배 · 기존 기사는 모두 포함 · 새로 늘어난 ${fmt.int(s.wideOnly)}건`} />
        <Stat label="구 배정된 기사 (제목만 → 위치 포함)" value={`${fmt.int(j1.match.with_district_title_only)} → ${fmt.int(j1.match.with_district_after)}건`} note={`서울 값 대체 구·월 ${fmt.share1(j1.seoul_fallback_share_title_only)} → ${fmt.share2(j1.seoul_fallback_share)}`} />
        <Stat label="제목·본문 지수 상관 (구·월)" value={`r = ${fmt.d2(s.corr.district_month.pearson)}`} note={`기사 한 건씩은 r = ${fmt.d2(s.corr.article.pearson)} · 서울 월 평균 r = ${fmt.d2(s.corr.seoul_month_mean.pearson)}`} />
      </div>
      <div className="mt-6 grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Panel title="모은 기사 수" description="두 검색식으로 내려받은 서울 부동산 기사 건수입니다. 같은 기사는 한 번만 셉니다.">
          <ul className="space-y-4 text-sm" aria-label="검색식별 기사 수 막대">
            {bars.map((b) => (
              <li key={b.label}>
                <div className="flex items-baseline justify-between gap-3">
                  <span className="text-ink-2">{b.label}</span>
                  <span className="tnum font-semibold text-ink">{fmt.int(b.n)}건</span>
                </div>
                <div className="mt-1 h-3 overflow-hidden rounded-sm bg-surface-2" role="presentation">
                  <div className="h-full rounded-sm bg-accent" style={{ width: `${(100 * b.n) / maxN}%` }} />
                </div>
              </li>
            ))}
          </ul>
          <p className="mt-4 break-words text-xs text-muted">넓힌 검색식: {s.query}</p>
        </Panel>
        <div className="space-y-3">
          <Caveat title="기사를 늘렸다고 집값 기사만 늘어난 것은 아닙니다">
            늘어난 {fmt.int(s.wideOnly)}건에는 대출·규제 일반 기사처럼 주택가격과 직접 관련 없는 기사도 섞입니다. 제목과 본문 앞부분 점수는 기업 뉴스의 호재·악재로 학습된 모델의 값이라 집값 방향을 직접 재지 않고, 사람 검증 전입니다.
          </Caveat>
          <Caveat tone="info" title="제목 점수와 본문 점수는 거의 같은 것을 재고 있습니다">
            구·월 지수끼리의 상관이 높아(r = {fmt.d2(s.corr.district_month.pearson)}) 본문 앞 {s.bodyChars}자를 읽는다고 새 정보가 크게 늘지는 않았습니다. 다만 기사 한 건씩 비교하면 상관이 낮아(r = {fmt.d2(s.corr.article.pearson)}) 개별 기사의 점수는 꽤 달랐습니다.
          </Caveat>
        </div>
      </div>
      <p className="mt-3 text-xs text-muted">{s.notice} 본문 원문은 저장하거나 공개하지 않았습니다.</p>
    </section>
  );
}

/* ================= Step 6: J1 / J2 models ================= */

export function AppendixJModelPanel() {
  const { bundle } = useWorkbench();
  const s = appendixJSummary(bundle.appendix_j);
  if (!s) return null;
  const rows: IntervalRow[] = s.per.flatMap((p) =>
    (p.h6?.vs_b0 ?? [])
      .slice()
      .sort((a, b) => (a.feature_group === "B1" ? 0 : 10) + MODELS.indexOf(a.model) - ((b.feature_group === "B1" ? 0 : 10) + MODELS.indexOf(b.model)))
      .map((c) => ({
        label: `${p.key} ${c.feature_group} ${c.model}`,
        sub: `vs 같은 모델 B0 · ${c.effective_nonoverlap_blocks ?? "—"}블록`,
        value: c.mean_error_difference_pp,
        ci: c.ci_95 ?? null,
        tone: toneOf(c.ci_95),
      })),
  );
  const [p1, p2] = s.per;
  const fmtRange = (lo: number, hi: number) => `${fmt.pp2(lo)} ~ ${fmt.pp2(hi)}`;
  return (
    <section className="mt-10" aria-labelledby="appj-model-title">
      <h2 id="appj-model-title" className={H2}>
        넓힌 검색어 지수로 다시 본 뉴스 이득 <Badge tone="caution">탐색적 · 부록 J</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        제목 지수(J1)와 본문 앞 {s.bodyChars}자 지수(J2)를 6·12·24개월 예측의 B1·B2에 넣고 같은 모델의 B0와 비교했습니다(시험 {monthLabel(p1.h6?.test_start ?? "")}–{monthLabel(p1.h6?.test_end ?? "")}). 차이는 같은 모델의 B − B0이며 음수면 뉴스가 도움이 된 것입니다. 추가로 뉴스 순서를 구 안에서 섞은 가짜 변수(씨앗 {p1.rfPlacebo.seeds}개)와 과거 평균도 비교했습니다.
      </p>
      <Takeaways
        items={[
          {
            figure: `랜덤포레스트 B1 ${fmt.pp2(p1.rfB1?.mean_error_difference_pp)} · ${fmt.pp2(p2.rfB1?.mean_error_difference_pp)}`,
            text: `6개월 개선(J1, J2)의 95% 구간이 모두 0을 벗어났고(${ciText(p1.rfB1?.ci_95)}, ${ciText(p2.rfB1?.ci_95)}), 섞은 뉴스 ${p1.rfPlacebo.seeds}번 모두보다 컸습니다${s.rfGainsBeatShuffles ? "" : "(일부는 아님)"}. 섞은 결과는 ${fmtRange(p1.rfPlacebo.shuffledMin, p1.rfPlacebo.shuffledMax)}(J1), ${fmtRange(p2.rfPlacebo.shuffledMin, p2.rfPlacebo.shuffledMax)}(J2)였습니다.`,
            source: "appendix_j · B1 − B0, 가짜 변수 검사 (6개월)",
          },
          {
            figure: `과거 평균보다 ${fmt.pp2(p1.rfVsMean?.mean_error_difference_pp)} 나쁨`,
            text: `그런데 같은 랜덤포레스트 B1이 단순한 과거 평균보다 J1 ${fmt.pp2(p1.rfVsMean?.mean_error_difference_pp)} ${ciText(p1.rfVsMean?.ci_95)}, J2 ${fmt.pp2(p2.rfVsMean?.mean_error_difference_pp)} ${ciText(p2.rfVsMean?.ci_95)} 더 틀렸습니다. 나쁜 모델이 조금 덜 나빠진 것이라 실제 예측 이득은 아닙니다.`,
            source: "appendix_j · B1 − 과거 평균 (6개월)",
          },
          {
            figure: `XGBoost는 섞은 뉴스 범위 ${s.xgbWithinShuffles ? "안" : "밖 포함"}`,
            text: `XGBoost B1의 개선(J1 ${fmt.pp2(p1.xgbB1?.mean_error_difference_pp)}, J2 ${fmt.pp2(p2.xgbB1?.mean_error_difference_pp)})은 뉴스를 섞어도 나오는 범위(J1 ${fmtRange(p1.xgbPlacebo.shuffledMin, p1.xgbPlacebo.shuffledMax)}, J2 ${fmtRange(p2.xgbPlacebo.shuffledMin, p2.xgbPlacebo.shuffledMax)}) ${s.xgbWithinShuffles ? "안에 있어" : "와 겹쳐"} 뉴스 정보로 보기 어렵습니다.`,
            source: "appendix_j · XGBoost B1 가짜 변수 검사",
          },
        ]}
      />
      <Caveat className="mt-4" tone="info" title="통계적으로 구별되는 작은 개선이 곧 쓸모 있는 예측은 아닙니다">
        6개월 랜덤포레스트 B1의 개선은 섞은 뉴스보다는 컸지만, 그 모델 자체가 과거 평균보다 약 {fmt.d1(p1.rfVsMean?.mean_error_difference_pp)}%p 나빴습니다. 그래서 이 결과는 ‘뉴스에 약한 정보가 있을 수 있다’는 가설로만 남기고, 실질적인 예측 이득은 없었다고 판정합니다.
      </Caveat>
      <Panel className="mt-6" title="B − B0 오차 차이와 95% 블록 구간 (6개월)">
        <ReadingGuide
          className="mb-4"
          items={[
            <>0보다 왼쪽이면 뉴스를 더한 모델이 덜 틀린 것이고, 오른쪽이면 더 틀린 것입니다. 가로 막대는 <Term id="blockBootstrap" /> 95% 구간입니다.</>,
            "진한 줄은 구간 전체가 0보다 왼쪽(개선), 어두운 줄은 오른쪽(악화)입니다. 회색은 0을 포함해 구별되지 않습니다.",
          ]}
        />
        <IntervalPlot ariaLabel="넓힌 검색어 지수 J1과 J2, 6개월 B1·B2와 B0의 오차 차이" negativeLabel="뉴스가 도움" positiveLabel="B0가 나음" digits={3} rows={rows} />
      </Panel>
      <div className="mt-6 grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-2">
        <Panel title="뉴스를 섞은 가짜 변수와 비교 (6개월 B1)" description={`구 안에서 월 순서를 섞은 뉴스 열로 같은 모델을 ${p1.rfPlacebo.seeds}번 다시 돌린 B1 − B0입니다. 원래 값이 섞은 값보다 확실히 작아야 뉴스 정보일 가능성이 있습니다.`}>
          <DataTable
            caption="원래 B1 − B0와 섞은 뉴스 범위"
            rows={s.per.flatMap((p) =>
              [
                { m: "선형회귀", x: p.linPlacebo },
                { m: "랜덤포레스트", x: p.rfPlacebo },
                { m: "XGBoost", x: p.xgbPlacebo },
              ].map(({ m, x }) => ({
                지수: p.key,
                모델: m,
                orig: x.original,
                lo: x.shuffledMin,
                hi: x.shuffledMax,
                verdict: x.beatsAllShuffles ? "섞은 뉴스보다 큼" : x.withinShuffleRange ? "섞은 범위 안" : "섞은 범위 밖(나쁨)",
              })),
            )}
            columns={[
              { key: "지수", label: "지수" },
              { key: "모델", label: "모델", className: "whitespace-nowrap" },
              { key: "orig", label: "원래(%p)", align: "right", render: (r) => fmt.signed2(r.orig as number) },
              { key: "lo", label: "섞은 최소", align: "right", render: (r) => fmt.signed2(r.lo as number) },
              { key: "hi", label: "섞은 최대", align: "right", render: (r) => fmt.signed2(r.hi as number) },
              { key: "verdict", label: "판정", className: "whitespace-nowrap" },
            ]}
          />
        </Panel>
        <Panel title="B1·B2 − 과거 평균 (6개월)" description="양수는 단순한 과거 평균이 더 낫다는 뜻입니다. 선형회귀는 과거 평균보다 나은 경우가 있지만 나머지는 크게 나쁩니다.">
          <DataTable
            caption="6개월 B1·B2와 과거 평균의 오차 차이"
            rows={s.per.flatMap((p) =>
              (p.h6?.vs_mean_baseline ?? [])
                .slice()
                .sort((a, b) => (a.feature_group === "B1" ? 0 : 10) + MODELS.indexOf(a.model) - ((b.feature_group === "B1" ? 0 : 10) + MODELS.indexOf(b.model)))
                .map((c) => ({ 지수: p.key, 설정: `${c.feature_group} ${c.model}`, d: c.mean_error_difference_pp, ci: ciText(c.ci_95, 1) })),
            )}
            columns={[
              { key: "지수", label: "지수" },
              { key: "설정", label: "설정", className: "whitespace-nowrap" },
              { key: "d", label: "− 과거 평균(%p)", align: "right", render: (r) => fmt.signed2(r.d as number) },
              { key: "ci", label: "95% 구간", align: "right", className: "whitespace-nowrap" },
            ]}
            maxHeight={360}
          />
        </Panel>
      </div>
      <Disclosure title="12·24개월 점추정과 6·12·24개월 B0 대비 표 보기" className="mt-4">
        <p className="mb-3 text-xs text-muted">12·24개월은 겹치지 않는 블록이 5개 미만이라 신뢰구간을 만들지 않았습니다. 점추정만 보며, 구간이 없으므로 결론에 쓰지 않습니다.</p>
        <DataTable
          caption="J1·J2의 예측 기간별 B − B0"
          rows={s.per.flatMap((p) =>
            J_HORIZONS.flatMap((h) =>
              (p.at(h)?.vs_b0 ?? []).map((c) => ({
                지수: p.key,
                기간: `${h}개월`,
                설정: `${c.feature_group} ${c.model}`,
                d: c.mean_error_difference_pp,
                ci: ciText(c.ci_95, 3),
              })),
            ),
          )}
          columns={[
            { key: "지수", label: "지수" },
            { key: "기간", label: "예측 기간", className: "whitespace-nowrap" },
            { key: "설정", label: "설정", className: "whitespace-nowrap" },
            { key: "d", label: "B − B0(%p)", align: "right", render: (r) => fmt.signed2(r.d as number) },
            { key: "ci", label: "95% 구간", align: "right", className: "whitespace-nowrap" },
          ]}
          maxHeight={380}
        />
      </Disclosure>
      <p className="mt-3 text-xs text-muted">{s.notice} 12·24개월은 구간을 보류했고, 다중 비교를 보정하지 않았습니다.</p>
    </section>
  );
}

/* ================= Step 6: appendix L, per-district effects ================= */

export function DistrictEffectsPanel() {
  const { bundle, geo } = useWorkbench();
  const de = bundle.district_effects;
  const ds = districtEffectsSummary(de);
  const [measure, setMeasure] = useState<DistrictMeasureKey>(de?.primary_measure ?? "classifier_location");
  const [model, setModel] = useState<string>("랜덤포레스트");
  if (!de || !ds) return null;
  const { real, placebo } = districtEffectModel(de, measure, model);
  const districts = real?.districts ?? [];
  const limit = Math.max(0.05, ...districts.map((d) => Math.abs(d.diff)));
  const isPrimary = measure === de.primary_measure;
  const cell = ds.cell(measure, model);
  const sorted = [...districts].sort((a, b) => a.diff - b.diff);
  const minMonths = districts.length ? Math.min(...districts.map((d) => d.months)) : 0;
  const maxMonths = districts.length ? Math.max(...districts.map((d) => d.months)) : 0;
  const flagged = districts.filter((d) => excludesZero(d) !== null);
  const traitRows = (real?.traits ?? []).map((t) => {
    const pt = placebo?.traits.find((x) => x.trait === t.trait);
    return { label: t.label, rho: t.spearman, p: t.perm_p, q: t.fdr_q, prho: pt?.spearman ?? null, pq: pt?.fdr_q ?? null };
  });
  const sigQ = (q: number | null) => q !== null && q < 0.1;
  const descriptive = real?.trait_interpretation !== "confirmatory_candidate";
  const nearConst = real?.near_constant_traits ?? [];
  const nearConstLabels = (real?.traits ?? []).filter((t) => nearConst.includes(t.trait)).map((t) => t.label);
  const rho = (v: number | null) => (v === null ? "—" : fmt.d2(v));
  const w = ds.wideXgb;
  const price = ds.trait("wide_title", "XGBoost", "price_level");
  const news = ds.trait("wide_title", "XGBoost", "news_volume");
  const lexNews = ds.trait("lexicon", "XGBoost", "news_volume");
  const lexJeonse = ds.trait("lexicon", "XGBoost", "jeonse_ratio");
  const p = ds.primaryRf;
  const measureOptions = DE_MEASURE_ORDER.map((m) => ({ value: m, label: DE_MEASURE_LABELS[m] }));

  return (
    <section className="mt-10" aria-labelledby="district-title">
      <h2 id="district-title" className={H2}>
        구마다 뉴스가 더 잘 먹는 곳이 있나 <Badge tone="caution">탐색적 · 부록 L · 6개월</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        위의 ‘서울 전체’ 비교를 구별로 쪼갠 것입니다. 구마다 같은 모델의 B1(뉴스 포함) − B0(뉴스 없음) 절대오차 차이를 구해 지도에 칠했습니다. 음수(청록)는 뉴스를 넣었더니 그 구에서 덜 틀렸다는 뜻이고, 양수(황토)는 더 틀렸다는 뜻입니다. 주 측정치는 {DE_MEASURE_LABELS[de.primary_measure].replace(" (주 측정치)", "")}이며 아래에서 측정치와 모델을 바꿔 볼 수 있습니다.
      </p>
      <Takeaways
        items={[
          {
            figure: `주 측정치 안정성 ρ ${rho(p.rho)} ≈ 섞은 뉴스 ${rho(p.placeboRho)}`,
            text: `${model === "랜덤포레스트" && isPrimary ? "지금 보는 설정처럼 " : ""}랜덤포레스트로 전반기와 후반기의 구별 순위를 비교하면 상관이 ${rho(p.rho)}(순열 p ${fmt.p(p.p)})로 안정적으로 보입니다. 하지만 뉴스를 섞은 가짜 뉴스에서도 ${rho(p.placeboRho)}(p ${fmt.p(p.placeboP)})가 나와, 구별 차이는 대부분 모델 구조에서 생긴 것이지 뉴스 때문이 아닙니다.`,
            source: "district_effects · 안정성 검정, 가짜 뉴스 대조",
          },
          {
            figure: `넓힌 제목 XGBoost ρ ${rho(w.rho)} vs 가짜 ${rho(w.placeboRho)}`,
            text: `가짜 뉴스에서는 안정성이 사라지는 설정 가운데 가장 뚜렷한 경우입니다(사전 지수의 선형회귀·XGBoost도 같은 유형이지만 사전 지수는 대부분의 구·월이 서울 평균 대체값입니다). 이 설정에서는 가격이 높은 구(ρ ${rho(price?.spearman ?? null)})와 뉴스가 많은 구(ρ ${rho(news?.spearman ?? null)})일수록 뉴스가 더 도움이 되는 쪽(음의 상관)이었습니다.`,
            source: "district_effects · wide_title XGBoost, 구 특성 상관",
          },
          {
            figure: "사전 지수 XGBoost는 반대 방향",
            text: `사전 지수 XGBoost는 뉴스가 많은 구에서 오히려 뉴스가 덜 도움이 되는 쪽(ρ ${rho(lexNews?.spearman ?? null)})이고 전세가율은 ρ ${rho(lexJeonse?.spearman ?? null)}였습니다. 측정치마다 방향이 달라 결론이 아니라 가설로만 남깁니다.`,
            source: "district_effects · lexicon XGBoost, 구 특성 상관",
          },
        ]}
      />
      <Caveat className="mt-4" tone="info" title="25개 구에서 ‘잘 먹는 구’가 우연히 생기는 이유">
        구가 25곳뿐이라, 뉴스를 일부러 섞어 넣은 가짜 뉴스로도 95% 구간이 0을 벗어나는 구가 몇 곳은 나옵니다(지금 보는 설정은 {cell.placeboImproving + cell.placeboWorsening}곳). 주사위를 25번 굴리면 몇 번은 높은 눈이 나오는 것과 같습니다. 그래서 어느 한 구가 눈에 띄는 것보다 ‘전반기와 후반기에 같은 구가 반복되는가’, ‘섞은 뉴스에서는 사라지는가’를 봐야 합니다.
      </Caveat>

      <div className="mt-6 grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        <Panel
          title="구별 B1 − B0 오차 차이 (6개월)"
          description={`${DE_MEASURE_LABELS[measure]} · ${model}. 같은 모델에서 뉴스를 넣었을 때 구별 평균 절대오차가 얼마나 달라졌는지입니다.`}
        >
          <div className="mb-4 grid gap-3">
            <Select id="de-measure" label="뉴스 측정치" value={measure} onValueChange={(v) => setMeasure(v as DistrictMeasureKey)} options={measureOptions} />
            <Segmented label="모델" value={model} onValueChange={setModel} options={DE_MODELS.map((m) => ({ value: m, label: m }))} />
          </div>
          <DistrictEffectMap geo={geo} districts={districts} limit={limit} ariaLabel={`서울 25개 구의 ${DE_MEASURE_LABELS[measure]} ${model} B1 − B0 오차 차이 지도`} />
          <DistrictEffectLegend limit={limit} className="mt-3" />
          <p className="mt-3 text-sm text-ink-2">
            95% 구간이 0을 벗어난 구는 뉴스가 도움 {cell.improving}곳, 해로움 {cell.worsening}곳입니다
            {flagged.length ? ` (${flagged.map((d) => `${d.gu}${excludesZero(d) === "helps" ? "▼" : "▲"}`).join(" ")}).` : "."} 구마다 시험 달이 {minMonths}~{maxMonths}개월로 달라, 달이 빠진 {districts.filter(withheld).length}개 구는 구간을 보류하고 빗금으로 표시했습니다.
          </p>
          <Disclosure title="구별 값 표 보기" className="mt-4">
            <DataTable
              caption={`구별 B1 − B0 차이, ${DE_MEASURE_LABELS[measure]} ${model}`}
              rows={sorted.map((d) => ({ 구: d.gu, diff: d.diff, ci: d.ci_95, first: d.diff_first_half, second: d.diff_second_half, months: d.months, mark: excludesZero(d), hold: withheld(d) }))}
              columns={[
                { key: "구", label: "구", className: "whitespace-nowrap" },
                { key: "diff", label: "차이(%p)", align: "right", render: (r) => fmt.signed2(r.diff as number) },
                { key: "ci", label: "95% 구간", align: "right", className: "whitespace-nowrap", render: (r) => (r.hold ? "구간 보류" : ciText(r.ci as [number, number] | null)) },
                { key: "first", label: "전반기", align: "right", render: (r) => fmt.signed2(r.first as number | null) },
                { key: "second", label: "후반기", align: "right", render: (r) => fmt.signed2(r.second as number | null) },
                { key: "months", label: "시험 달", align: "right" },
                { key: "mark", label: "구간", render: (r) => (r.hold ? "보류" : r.mark === "helps" ? "0보다 작음" : r.mark === "hurts" ? "0보다 큼" : "0 포함") },
              ]}
              maxHeight={360}
            />
          </Disclosure>
        </Panel>

        <div className="space-y-6">
          <Panel
            title="안정성 검정: 진짜 뉴스 vs 가짜 뉴스"
            description="시험 기간을 전반기와 후반기로 나눠 구별 순위의 상관(ρ)을 구했습니다. 가짜 뉴스(구 안에서 월 순서를 섞음)에서도 비슷하면 구별 차이는 뉴스가 아닙니다."
          >
            <div className="grid grid-cols-2 gap-3">
              <Stat label={<><Term id="districtStability" /> · 진짜 뉴스</>} value={`ρ ${rho(cell.rho)}`} note={`순열 p ${fmt.p(cell.p)} · ${real?.stability.first_half} / ${real?.stability.second_half}`} />
              <Stat label="가짜 뉴스(섞음)" value={`ρ ${rho(cell.placeboRho)}`} note={`순열 p ${fmt.p(cell.placeboP)}`} />
            </div>
            <p className="mt-3 text-sm text-ink-2">
              {cell.stable && cell.placeboStable
                ? "진짜와 가짜 모두 안정적이라 구별 차이는 뉴스 때문이라고 할 수 없습니다."
                : cell.stable && !cell.placeboStable
                  ? "진짜 뉴스에서만 안정적이라 뉴스 정보가 구별 차이를 만들었을 가능성이 남습니다. 다만 하나의 설정이고 다중 비교를 보정하지 않았습니다."
                  : "진짜 뉴스에서 안정적이라는 근거가 약합니다."}
            </p>
            <div className="mt-4">
              <DataTable
                caption="측정치·모델별 안정성 ρ, 진짜 뉴스와 가짜 뉴스"
                rows={ds.stab.map((x) => ({ 측정치: DE_MEASURE_LABELS[x.measure].replace(" (주 측정치)", ""), 모델: x.model, rho: x.rho, prho: x.placeboRho, flag: x.stable && !x.placeboStable ? "진짜만" : x.stable && x.placeboStable ? "둘 다" : "—", primary: x.measure === measure && x.model === model }))}
                columns={[
                  { key: "측정치", label: "측정치", className: "min-w-[8rem]" },
                  { key: "모델", label: "모델", className: "whitespace-nowrap" },
                  { key: "rho", label: "진짜 ρ", align: "right", render: (r) => rho(r.rho as number | null) },
                  { key: "prho", label: "가짜 ρ", align: "right", render: (r) => rho(r.prho as number | null) },
                  { key: "flag", label: "안정(p<0.05)", className: "whitespace-nowrap" },
                ]}
                highlight={(r) => r.primary as boolean}
                maxHeight={320}
              />
            </div>
          </Panel>
        </div>
      </div>

      <Panel
        className="mt-6"
        title={<>구 특성과의 상관: 어떤 구에서 뉴스가 더 도움이 되나 <Badge tone={descriptive ? "neutral" : "caution"}>{descriptive ? "기술용 · 확증 아님" : "확증 후보 · 가설"}</Badge></>}
        description={`${DE_MEASURE_LABELS[measure]} · ${model}. 상관(ρ)이 음수면 그 특성이 큰 구일수록 뉴스가 더 도움이 되는 쪽입니다. 특성은 학습 기간(${de.conventions.traits_period}) 자료로만 계산했습니다. 굵은 줄은 보정 후 q < 0.1입니다.`}
      >
        <DataTable
          caption="구별 효과와 구 특성의 스피어만 상관, 진짜 뉴스와 가짜 뉴스"
          rows={traitRows}
          columns={[
            { key: "label", label: "구 특성", className: "min-w-[10rem]" },
            { key: "rho", label: "진짜 뉴스 ρ", align: "right", render: (r) => <span className={sigQ(r.q as number) ? "font-semibold text-ink" : ""}>{rho(r.rho as number)}</span> },
            { key: "q", label: "q", align: "right", render: (r) => fmt.p(r.q as number) },
            { key: "prho", label: "가짜 뉴스 ρ", align: "right", render: (r) => <span className={sigQ(r.pq as number | null) ? "font-semibold text-ink" : ""}>{rho(r.prho as number | null)}</span> },
            { key: "pq", label: "q", align: "right", render: (r) => fmt.p(r.pq as number | null) },
          ]}
          highlight={(r) => sigQ(r.q as number)}
        />
        <p className="mt-3 text-sm text-ink-2">
          {descriptive
            ? "이 설정은 전반기·후반기 안정성 검정을 통과하지 못해, 아래 상관은 구 특성을 묘사하는 참고용입니다. 원인이나 확증으로 읽지 않습니다."
            : "이 설정은 안정성 검정(진짜 뉴스 기준)을 통과해 확증 후보로 표시하지만, 섞은 뉴스에서도 안정적인지 함께 봐야 하며 가설로만 둡니다."}
          {nearConstLabels.length > 0 && ` ‘${nearConstLabels.join("’·‘")}’은 구마다 값이 거의 같아 상관을 해석하지 않습니다.`}
        </p>
        <p className="mt-3 text-xs text-muted">
          가짜 뉴스에서도 특성과의 상관이 크게 나오는 설정이 많습니다. 트리 모델은 뉴스를 섞어도 구 특성에 따라 오차가 달라지기 때문입니다. 구 특성끼리도 서로 강하게 얽혀 있어(가격·뉴스량 등) 25개 구로는 어느 특성이 원인인지 가를 수 없습니다.
        </p>
      </Panel>
      <p className="mt-3 text-xs text-muted">
        {de.notice} {de.limitations?.join(" ")} 이 항목은 가설일 뿐이며, 새 기간 자료로 확인하기 전에는 결론으로 쓰지 않습니다.
      </p>
    </section>
  );
}
