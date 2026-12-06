import { useState, type ReactNode } from "react";
import { Caveat, DataTable, Panel, Stat, Takeaways } from "@/components/common";
import { ReadingGuide, Term } from "@/components/easy";
import { InfoTimingTimeline } from "@/components/InfoTimingTimeline";
import { IntervalPlot, type IntervalRow } from "@/components/IntervalPlot";
import { Seal } from "@/components/Seal";
import { StepHeader } from "@/components/Shell";
import { Badge } from "@/components/ui/badge";
import { Disclosure } from "@/components/ui/disclosure";
import { Segmented } from "@/components/ui/segmented";
import { useWorkbench } from "@/lib/context";
import type { StudyV2Comparison, StudyV2Run } from "@/lib/data";
import { fmt } from "@/lib/format";
import { classifierHoldout, horizonSeals, pairLabel, pairNote, passes, relChange, studyV2Summary, V2_GROUP_LABELS, V2_HORIZONS, YT_INDEX_LABELS, YT_X_SECTION, type ExtensionSummary, type ReplicationSummary, type V2Summary, type YoutubeExpandedSummary, type YoutubeSummary } from "@/lib/studyV2";

const H2 = "flex flex-wrap items-center gap-2 text-xl font-semibold tracking-[-0.015em] text-ink";
const lead = "mt-1 max-w-[70ch] text-sm text-ink-2";
const pctAbs = (v: number) => fmt.share1(Math.abs(v));
const rangeText = (a: number, b: number) => `${fmt.share1(Math.min(a, b))}~${fmt.share1(Math.max(a, b))}`;

export function Step10StudyV2() {
  const { bundle } = useWorkbench();
  const s = studyV2Summary(bundle.study_v2);
  if (!s) {
    return (
      <>
        <StepHeader n={10} />
        <Caveat title="연구 v2 결과가 패키지에 없습니다">데이터 패키지에 study_v2 블록이 없어 이 단계를 채우지 못했습니다.</Caveat>
      </>
    );
  }
  const { q, verdict, rep, ext, yt, ytx } = s;

  return (
    <>
      <StepHeader n={10} />
      <Takeaways
        items={[
          {
            figure: `1개월 · 오차 ${pctAbs(relChange(s.fPlus1))} 감소는 시점 때문`,
            text: `설문(S − F)과 뉴스(N − F)는 ${s.months}개월 시험에서 오차를 ${rangeText(relChange(q.Q2), relChange(q.Q1))} 줄여 Holm 보정 뒤에도 유의했습니다. 그러나 설문 뒤 월말까지 공개된 주간 가격(F+)만 더해도 ${pctAbs(relChange(s.fPlus1))} 줄었고, 그 위에서는 설문·뉴스 이득이 유의하지 않았습니다. 6개월 앞은 보정 뒤 유의한 비교가 없었습니다.`,
            source: "연구 v2 · 사전 등록 Q1·Q2, §8 시점 점검(탐색적)",
          },
          ...(rep
            ? [
                {
                  figure: `3개월 · 새 기간에서 ${rep.c2Pass ? "재현됨" : "재현 실패"}`,
                  text: `결과를 보기 전에 고정한 확증 검정 C2(서울 ${rep.r.c2_sample.origins.replace(/-\d{2}/g, "").replace("~", "–")}년, 2020년대와 겹치지 않음)에서 설문 이득은 오차 ${fmt.d3(rep.c2.mae_a_pp)} → ${fmt.d3(rep.c2.mae_b_pp)}%p(${fmt.share1(rep.c2Rel)})였고 단측 p ${fmt.p(rep.c2.dm_one_sided_p)}입니다. 방향 적중률은 ‘항상 상승’과 같아 방향 예측은 나아지지 않았습니다.`,
                  source: "연구 v2 · §9 확증 검정 C2",
                },
                {
                  figure: `가짜 변수 ${rep.draws}개 · 최대 ${rep.maxBeating}번 넘음`,
                  text: `실제 변수와 자기상관이 같은 가짜 계열 ${rep.draws}번 중 실제 이득을 넘은 횟수는 ${rep.beatingAny.length === 0 ? "모든 비교에서 0번" : `많아야 ${rep.maxBeating}번`}이었습니다. 다만 격자를 넓히면 §8 뉴스 3개월은 구간이 0에 닿아 ${rep.news3Unstable ? "불안정" : "안정"}합니다.`,
                  source: "연구 v2 · §9 강한 가짜 변수 검사·넓힌 α 재계산",
                },
              ]
            : []),
          ...(ext
            ? [
                {
                  figure: `딥러닝 분류기 · 정확도 ${fmt.share1(ext.dl.accuracy)}`,
                  text: `미세조정한 딥러닝 분류기는 같은 보류 표본에서 TF-IDF(${fmt.share1(ext.tf.accuracy)})보다 주석 라벨과 더 잘 일치했습니다. 사람 판단의 정확도가 아니라 주석자와의 일치도입니다. 1개월 N − F 이득은 두 기간에 고르게 나타났고, 3개월 N+ − F+ 이득은 2022년 이후에 몰려 있습니다.`,
                  source: "연구 v2 · §9 보조·탐색적",
                },
              ]
            : []),
          ...(yt
            ? [
                ytx?.noEffect
                  ? {
                      figure: `유튜브 · 확대 표본 ${fmt.int(ytx.x.collection.videos_selected)}개`,
                      text: `처음 표본은 2022년 이후 월 중앙값 ${fmt.int(yt.m.title_coverage_from_origins.per_month_median)}개라 ‘판단 불가’였습니다. 공식 API로 영상을 월 ${fmt.int(ytx.m.count_distribution_from_origins.median)}개 안팎까지 늘려 다시 보니, 3개월 앞에서는 이득이 없었고 1개월 앞에서는 제목·설명란 지수 모두 오히려 오차가 유의하게 커졌습니다. 이 측정·설계 안에서는 ‘효과 없음’입니다.`,
                      source: `연구 v2 · ${YT_X_SECTION} 유튜브 표본 확대(탐색적)`,
                    }
                  : {
                      figure: `유튜브 · ${yt.rows.length}개 중 ${yt.sig}개 유의`,
                      text: `제목·설명란·댓글 지수 ${yt.rows.length}개 비교 어디서도 보정 뒤 유의한 이득이 없었습니다. 2022년 이후 영상은 월 중앙값 ${fmt.int(yt.m.title_coverage_from_origins.per_month_median)}개라 검정력이 매우 낮아, ‘효과 없음’이 아니라 ‘판단할 수 없음’입니다.`,
                      source: "연구 v2 · §10 유튜브 보조 분석(탐색적)",
                    },
              ]
            : []),
        ]}
      />

      <WhyV2 s={s} />
      <PrimaryResults s={s} />
      <TimingTwist s={s} />
      {rep && <Replication rep={rep} />}
      {rep && <PlaceboTable rep={rep} />}
      {rep && <WideAlpha rep={rep} />}
      {ext && <DeepLearning ext={ext} />}
      {yt && <Youtube yt={yt} ytx={ytx} />}

      {/* ---- 4. verdict ---- */}
      <section className="mt-12" aria-labelledby="v2-verdict">
        <h2 id="v2-verdict" className={H2}>
          판정: 예측 기간마다 다릅니다 <Badge tone="caution">결과를 본 뒤 추가한 점검 포함</Badge>
        </h2>
        <p className={lead}>인장 하나가 아니라 예측 기간마다 하나씩입니다. 같은 설문·뉴스 정보가 1개월에서는 ‘시점’이었고, 3개월에서는 작지만 남았습니다.</p>
        <ol className="mt-5 grid gap-px overflow-hidden rounded-2xl border border-line-strong bg-line sm:grid-cols-3" aria-label="예측 기간별 판정">
          {horizonSeals(verdict).map((h) => (
            <li key={h.horizon} className="flex items-center gap-4 bg-surface p-5 sm:flex-col sm:items-start sm:gap-3">
              <Seal lines={h.seal} label={`${h.horizon} 판정: ${h.caption}${h.tentative ? " (탐색적)" : ""}`} size="sm" press className="shrink-0 [--seal-size:5.5rem] sm:[--seal-size:6.25rem]" />
              <div className="min-w-0">
                <p className="text-xs font-semibold text-muted">{h.horizon}</p>
                <p className="font-serif text-lg font-semibold leading-snug text-ink">
                  {h.caption}
                  {h.tentative && <span className="ml-1 text-sm font-medium text-muted">(탐색적)</span>}
                </p>
                <p className="mt-1 text-sm leading-relaxed text-ink-2">{verdictReason(h.horizon, s)}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <SideResults s={s} />
      <Details s={s} />
    </>
  );
}

function verdictReason(horizon: string, s: V2Summary) {
  if (horizon === "1개월") return `주 결과는 유의했지만, 월중 주간 가격을 알고 나면 설문·뉴스의 이득이 사라집니다.`;
  if (horizon === "3개월" && s.verdict.h3SurveyReplicated && s.rep) {
    const wide = s.rep.news3?.wide_grid;
    return `겹치지 않는 2016–2019년의 사전 등록 확증 검정에서 설문 이득이 다시 나타났습니다(단측 p ${fmt.p(s.rep.c2.dm_one_sided_p)}). 뉴스 이득은 격자를 넓히면 구간 ${fmt.ci(wide?.ci_95, 3)}로 0에 닿아 약합니다.`;
  }
  if (horizon === "3개월") return `주간 가격 통제, 설문 이전 기사만, 가격 보도 제외 ${s.rob3.length}개 점검 모두에서 이득이 남았습니다. 결과를 본 뒤 추가한 점검이라 가설로만 둡니다.`;
  return `보정 뒤 유의한 비교가 없습니다. 더 긴 기간은 독립 구간이 적어 결론을 내리지 않습니다.`;
}

/* ================= 1. why v2 ================= */

function WhyV2({ s }: { s: V2Summary }) {
  const { bundle } = useWorkbench();
  const clf = bundle.study_v2 ? classifierHoldout(bundle.study_v2) : null;
  const d = s.districts.Q1;
  const testStart = d.first_half.split("~")[0];
  const testEnd = d.second_half.split("~")[1];
  const fixes: [string, string][] = [
    ["예측 기간이 길어 독립된 구간이 너무 적었다", `KB 아파트 매매가격지수로 ${s.horizons.map((h) => `${h}`).join("·")}개월 뒤를 맞힙니다. 시험 달이 ${s.months}개로 늘어 구간 추정이 가능해졌습니다.`],
    ["시험한 국면이 하나뿐이었다", `${testStart}부터 매월 다시 학습하는 확장 창으로, 코로나 급등기·2022년 하락·이후 회복을 모두 시험에 넣었습니다(~${testEnd}).`],
    ["정답이 거래가 중앙값이라 흔들렸다", "품질을 보정한 KB 아파트 매매가격지수의 변화율을 정답으로 씁니다. 거래가 몇 건 안 되는 구·월의 우연이 줄어듭니다."],
    ["심리 측정을 검증하지 못했다", "KB 설문(매수우위·매매가격 전망·매매거래활발)을 기준으로 삼고, 뉴스는 학습 가능한 분류 모델로 정확도를 확인했습니다."],
    ["비교할 상한이 없었다", "설문 심리를 ‘뉴스가 따라가야 할 천장’으로 두고, 결과를 보기 전에 최소 탐지 효과를 계산해 두었습니다."],
  ];
  return (
    <section className="mt-12" aria-labelledby="v2-why">
      <h2 id="v2-why" className={H2}>
        왜 다시 했나: v1의 약점 다섯 가지 <Badge tone="accent">사전 등록</Badge>
      </h2>
      <p className={lead}>v1(0~9단계)은 <Term id="preregistration">사전 등록</Term>한 대로 돌렸지만 결과가 영(0)이었고, 그 원인이 설계 약점인지 정말 효과가 없어서인지 가를 수 없었습니다. v2는 약점을 먼저 고친 뒤 같은 질문을 다시 물었습니다.</p>
      <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <Panel title="약점과 고친 점">
          <ol className="divide-y divide-line">
            {fixes.map(([weak, fix], i) => (
              <li key={weak} className="grid gap-x-4 gap-y-1 py-3 first:pt-0 last:pb-0 sm:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]">
                <p className="flex gap-2 text-sm font-semibold text-ink">
                  <span className="tnum grid size-6 shrink-0 place-items-center rounded-sm border border-accent font-serif text-xs font-bold text-accent">{i + 1}</span>
                  <span>{weak}</span>
                </p>
                <p className="text-sm leading-relaxed text-ink-2 max-sm:pl-8">{fix}</p>
              </li>
            ))}
          </ol>
        </Panel>
        <div className="space-y-6">
          <Panel title="뉴스 방향 분류기" description={clf ? `${clf.trainPeriod}년 제목으로만 학습` : "분류기 지표 없음"}>
            {clf && (
              <div className="grid grid-cols-3 gap-3">
                <Stat label="정확도" value={fmt.d3(clf.accuracy)} note="이후 기간" />
                <Stat label="다수 클래스" value={fmt.d3(clf.majorityShare)} note="항상 찍을 때" />
                <Stat label="κ" value={fmt.d2(clf.kappa)} note="우연 보정" />
              </div>
            )}
            <p className="mt-3 text-sm text-ink-2">
              <Term id="tfidfClassifier" />로 만든 단순한 분류 모델입니다. 학습용 정답 라벨은 이미 받아 둔 주석을 썼고, 측정치는 TF-IDF와 로지스틱 회귀입니다. 항상 다수 클래스만 찍는 것보다는 낫지만 완전하지 않습니다.
            </p>
          </Panel>
          <Panel title="모델과 비교 방식">
            <ul className="space-y-2 text-sm text-ink-2">
              <li>
                <Term id="ridge" />에 구별 <Term id="fixedEffect" />를 넣었습니다. 변수군은 F(기본) → S(설문)·N(뉴스) → SN(둘 다)입니다.
              </li>
              <li>
                결과를 보기 전에 <Term id="mde" />를 계산했습니다: {fmt.d3(s.power.mde_mae_difference_pp)}%p(F 오차의 {fmt.share1(s.power.mde_relative_to_f_mae)}).
              </li>
            </ul>
          </Panel>
        </div>
      </div>
    </section>
  );
}

/* ================= 2. pre-registered primary results ================= */

function PrimaryResults({ s }: { s: V2Summary }) {
  const rows = [
    { key: "Q1", label: "Q1 설문", c: s.q.Q1 },
    { key: "Q2", label: "Q2 뉴스", c: s.q.Q2 },
  ];
  return (
    <section className="mt-12" aria-labelledby="v2-primary">
      <h2 id="v2-primary" className={H2}>
        사전 등록한 주 결과: 1개월 앞 <Badge tone="accent">사전 등록</Badge>
      </h2>
      <p className={lead}>
        F(기본 변수) 위에 설문(S) 또는 뉴스(N)를 더하면 평균 절대 오차(<Term id="mae" />)가 줄어드는지 봤습니다. 두 질문을 <Term id="holm">Holm 보정</Term>으로 함께 검정했습니다.
      </p>
      <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Panel title="Q1·Q2: 오차가 줄었나 (1개월, 릿지 + 구 고정효과)">
          <DataTable
            caption="사전 등록 주 결과 Q1·Q2의 오차 비교"
            rows={rows.map((r) => ({
              질문: r.label,
              비교: pairLabel(r.c),
              a: r.c.mae_a_pp,
              b: r.c.mae_b_pp,
              d: r.c.diff_b_minus_a_pp,
              rel: relChange(r.c),
              ci: r.c.ci_95,
              dm: r.c.dm_absolute.p_value,
              holm: r.c.holm_p,
              ok: r.c.reject_5pct_holm,
            }))}
            columns={[
              { key: "질문", label: "질문", className: "whitespace-nowrap font-semibold" },
              { key: "비교", label: "비교", className: "whitespace-nowrap" },
              { key: "a", label: "A 오차(%p)", align: "right", render: (r) => fmt.d3(r.a as number) },
              { key: "b", label: "B 오차(%p)", align: "right", render: (r) => fmt.d3(r.b as number) },
              { key: "d", label: "B − A(%p)", align: "right", render: (r) => <span className="font-semibold">{fmt.pp3(r.d as number)}</span> },
              { key: "rel", label: "상대 변화", align: "right", render: (r) => fmt.share1(r.rel as number) },
              { key: "ci", label: "95% 구간", align: "right", className: "whitespace-nowrap", render: (r) => fmt.ci(r.ci as [number, number] | null, 3) },
              { key: "dm", label: "DM p", align: "right", render: (r) => fmt.p(r.dm as number) },
              { key: "holm", label: "Holm p", align: "right", render: (r) => fmt.p(r.holm as number) },
              { key: "ok", label: "판정", render: (r) => <span className="seal-inline">{r.ok ? "유의" : "아님"}</span> },
            ]}
          />
          <p className="mt-3 text-xs text-muted">
            오차 단위는 KB 지수의 1개월 뒤 변화율 %p입니다. B − A가 음수면 B(설문·뉴스를 더한 모델)가 덜 틀렸다는 뜻이고, <Term id="dieboldMariano" /> 검정은 절대오차 기준입니다.
          </p>
        </Panel>
        <Panel title="사전에 계산한 탐지력" description={<>결과를 보기 전에 정한 <Term id="mde" />와 비교</>}>
          <div className="grid grid-cols-2 gap-3">
            <Stat label="최소 탐지 효과" value={`${fmt.d3(s.power.mde_mae_difference_pp)}%p`} note={`F 오차의 ${fmt.share1(s.power.mde_relative_to_f_mae)} · 검정력 ${fmt.share1(s.power.power)}`} />
            <Stat label="시험 달" value={`${s.months}개월`} note={`표준오차 ${fmt.d3(s.power.standard_error_pp)}%p`} />
          </div>
          <p className="mt-3 text-sm text-ink-2">
            관측한 개선은 Q1 {fmt.pp3(s.q.Q1.diff_b_minus_a_pp)}, Q2 {fmt.pp3(s.q.Q2.diff_b_minus_a_pp)}로 최소 탐지 효과의 {fmt.d2(Math.abs(s.q.Q1.diff_b_minus_a_pp) / s.power.mde_mae_difference_pp)}배, {fmt.d2(Math.abs(s.q.Q2.diff_b_minus_a_pp) / s.power.mde_mae_difference_pp)}배입니다. 겨우 보이는 크기라, 이 결과가 진짜 효과인지 다른 이유가 있는지 따로 확인해야 했습니다.
          </p>
        </Panel>
      </div>
    </section>
  );
}

/* ================= 3. the twist: timing robustness ================= */

function TimingTwist({ s }: { s: V2Summary }) {
  const [h, setH] = useState<string>("1");
  const horizon = Number(h);
  const list = s.horizonRows(horizon);
  const rows: IntervalRow[] = list.map((c) => ({
    label: pairLabel(c),
    sub: pairNote(c),
    value: c.diff_b_minus_a_pp,
    ci: c.ci_95,
    tone: passes(c) ? "emphasis" : "muted",
  }));
  const r1 = s.r1;
  return (
    <section className="mt-12" aria-labelledby="v2-twist">
      <h2 id="v2-twist" className={H2}>
        반전: 이득은 ‘정보’가 아니라 ‘시점’이었다 <Badge tone="caution">탐색적 · 주 결과를 본 뒤 추가</Badge>
      </h2>
      <p className={lead}>
        주 결과가 간신히 유의한 것을 보고 시점을 의심했습니다. KB 월간 설문은 매달 15일 무렵 조사하는데, 우리가 예측을 출발하는 월말에는 그 뒤 반 달의 주간 가격이 이미 공개돼 있기 때문입니다. 주 결과 판정은 바꾸지 않고, 해석만 제한하는 점검을 붙였습니다.
      </p>

      <Panel className="mt-5" title={<>쉽게 풀면: <Term id="infoTiming" />란</>} description="맞혀야 하는 한 달의 앞 절반이 예측을 시작하기 전에 이미 지나 있었습니다.">
        <InfoTimingTimeline />
        <div className="mt-5 grid gap-4 border-t border-line pt-4 text-sm leading-relaxed text-ink-2 md:grid-cols-2">
          <p>
            <strong className="text-ink">무슨 일이 생겼나.</strong> 설문과 뉴스는 15일 이후의 가격 움직임과 함께 움직입니다. 그런데 그 움직임은 월말에 이미 주간 가격으로 공개된 정보입니다. 모델은 ‘미래’를 맞힌 것이 아니라, 이미 지난 앞 절반의 힌트를 설문·뉴스에서 읽었을 수 있습니다.
          </p>
          <p>
            <strong className="text-ink">어떻게 확인했나.</strong> 이미 공개된 주간 가격 변화(F+)를 모델에 직접 넣었습니다. 월중 가격 변화는 다음 달 정답과 상관이 {fmt.d2(r1.corr_post_survey_ret_target_1)}, 뉴스 점수와도 {fmt.d2(r1.corr_post_survey_ret_news_tone)}입니다. 이 정보를 넣으면 설문·뉴스가 더할 몫이 사라지는지 봤습니다.
          </p>
        </div>
      </Panel>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Panel title="1개월 앞 결과가 어떻게 무너졌나" description="점검 순서대로 읽습니다. 오차 단위는 %p입니다.">
          <ol className="space-y-3 text-sm leading-relaxed text-ink-2">
            <Step k="①" ok>
              월중 주간 가격(F+)만 더해도 F의 오차가 <strong className="text-ink">{pctAbs(relChange(s.fPlus1))}</strong> 줄었습니다({fmt.pp3(s.fPlus1.diff_b_minus_a_pp)}, 보정 q {fmt.p(s.fPlus1.bh_q)}). 설문이 낸 이득({fmt.pp3(s.q.Q1.diff_b_minus_a_pp)})의 약 {fmt.d1(Math.abs(s.fPlus1.diff_b_minus_a_pp / s.q.Q1.diff_b_minus_a_pp))}배입니다.
            </Step>
            <Step k="②">
              그 위에 설문(S+)이나 뉴스(N+)를 더해도 이득은 유의하지 않았습니다(보정 q {fmt.p(s.sPlus1.bh_q)}, {fmt.p(s.nPlus1.bh_q)}).
            </Step>
            <Step k="③">
              설문 조사 이전에 나온 기사만 쓴 뉴스(<span className="tnum">{fmt.share1(s.keptShareR2)}</span>의 기사가 남음)도 1개월 이득이 사라졌습니다(보정 q {fmt.p(s.nR2h1.bh_q)}).
            </Step>
            <Step k="④" neutral>
              가격 보도 제목(전체의 {fmt.share1(s.droppedShareR3)})을 빼도 뉴스의 1개월 이득은 남았습니다(보정 q {fmt.p(s.nR3h1.bh_q)}). 그래서 ‘가격 기사를 따라 쓴 것’만으로는 설명되지 않고, 시점 효과가 주된 설명입니다.
            </Step>
          </ol>
        </Panel>
        <Panel title="3개월에는 다릅니다" description="같은 점검을 3개월 앞에서 하면 이득이 살아남습니다.">
          <div className="grid grid-cols-2 gap-3">
            {s.rob3Gains
              .filter((c) => c.b === "S+" || c.b === "N+")
              .map((c) => (
                <Stat key={c.b} label={`${pairLabel(c)} · 주간 가격 통제`} value={fmt.share1(relChange(c))} note={`${fmt.pp3(c.diff_b_minus_a_pp)} · 보정 q ${fmt.p(c.bh_q)}`} />
              ))}
          </div>
          <p className="mt-3 text-sm text-ink-2">
            3개월 앞은 월중 주간 가격이 이미 알려 주는 몫이 작고, 설문·뉴스에는 그 너머의 정보가 남습니다. 다만 <Term id="exploratory">결과를 본 뒤 추가한 점검</Term>이고 {s.rob3.length}개 점검 안에서만 거짓 발견률(<Term id="fdr">BH</Term>)을 보정했습니다.
          </p>
        </Panel>
      </div>

      <Panel className="mt-6" title="모든 비교를 한 장에" description="점은 B − A 오차 차이, 막대는 95% 구간입니다. 진한 행은 사전에 정한 보정을 통과한 비교입니다.">
        <Segmented
          label="예측 기간"
          value={h}
          onValueChange={setH}
          options={V2_HORIZONS.map((x) => ({ value: String(x), label: `${x}개월 앞` }))}
          className="mb-4 max-w-md"
        />
        <ReadingGuide
          className="mb-4"
          items={[
            <>0의 왼쪽이면 B가 더 적게 틀렸다는 뜻입니다. 구간이 0을 걸치면 차이를 0과 구별할 수 없습니다.</>,
            <>
              <strong>+</strong>가 붙은 변수군은 월중 주간 가격(F+)을 함께 넣은 것입니다. 1개월에서는 <span className="whitespace-nowrap">F+ − F</span>만 크게 이기고 그 위의 설문·뉴스는 0을 걸칩니다.
            </>,
          ]}
        />
        <IntervalPlot rows={rows} digits={3} ariaLabel={`${horizon}개월 앞 비교의 B − A 평균 절대오차 차이와 95% 구간`} negativeLabel="B가 덜 틀림" positiveLabel="B가 더 틀림" />
        <Disclosure title="숫자 표 보기" className="mt-4">
          <DataTable
            caption={`${horizon}개월 앞 비교의 오차와 보정된 p`}
            rows={list.map((c) => ({ c, 비교: pairLabel(c) }))}
            columns={[
              { key: "비교", label: "비교", className: "whitespace-nowrap font-semibold" },
              { key: "a", label: "A 오차", align: "right", render: (r) => fmt.d3((r.c as StudyV2Comparison).mae_a_pp) },
              { key: "b", label: "B 오차", align: "right", render: (r) => fmt.d3((r.c as StudyV2Comparison).mae_b_pp) },
              { key: "d", label: "B − A", align: "right", render: (r) => fmt.pp3((r.c as StudyV2Comparison).diff_b_minus_a_pp) },
              { key: "rel", label: "상대", align: "right", render: (r) => fmt.share1(relChange(r.c as StudyV2Comparison)) },
              { key: "ci", label: "95% 구간", align: "right", className: "whitespace-nowrap", render: (r) => fmt.ci((r.c as StudyV2Comparison).ci_95, 3) },
              { key: "p", label: "보정 p", align: "right", render: (r) => { const c = r.c as StudyV2Comparison; return `${fmt.p(c.holm_p ?? c.bh_q)} ${c.holm_p !== undefined ? "Holm" : "BH"}`; } },
              { key: "ok", label: "통과", render: (r) => (passes(r.c as StudyV2Comparison) ? "예" : "아니오") },
            ]}
            highlight={(r) => passes(r.c as StudyV2Comparison)}
            maxHeight={380}
          />
        </Disclosure>
      </Panel>
    </section>
  );
}

function Step({ k, children, ok, neutral }: { k: string; children: ReactNode; ok?: boolean; neutral?: boolean }) {
  return (
    <li className="flex gap-3">
      <span className={`tnum grid size-6 shrink-0 place-items-center rounded-full border font-serif text-xs font-bold ${ok ? "border-accent bg-accent text-accent-ink" : neutral ? "border-line-strong text-muted" : "border-accent text-accent"}`}>{k}</span>
      <span className="min-w-0">{children}</span>
    </li>
  );
}

/* ================= 4. replication, placebo, wide alpha, deep learning, YouTube ================= */

function Replication({ rep }: { rep: ReplicationSummary }) {
  const c = rep.c2;
  const sp = c.strong_placebo;
  const dir = c.direction_b;
  const period = rep.r.c2_sample.origins.replace(/-\d{2}/g, "").replace("~", "–");
  const rows = [
    { 항목: "F+ 기준 모델 오차", v: `${fmt.d3(c.mae_a_pp)}%p` },
    { 항목: "S+ (설문 추가) 오차", v: `${fmt.d3(c.mae_b_pp)}%p` },
    { 항목: "차이 (S+ − F+)", v: `${fmt.pp3(c.diff_b_minus_a_pp)} (${fmt.share1(rep.c2Rel)})` },
    { 항목: "95% 구간", v: fmt.ci(c.ci_95, 3) },
    { 항목: "단측 DM p (Holm 보정 뒤)", v: `${fmt.p(c.dm_one_sided_p)} (${fmt.p(c.holm_p)})` },
    { 항목: "강한 가짜 변수 검사", v: sp ? `${sp.draws}번 중 ${sp.at_least_as_good}번 · p ${fmt.p(sp.empirical_p)}` : "—" },
  ];
  return (
    <section className="mt-12" aria-labelledby="v2-c2">
      <h2 id="v2-c2" className={H2}>
        다른 기간에서 다시 확인 (확증 검정) <Badge tone="accent">사전 등록</Badge>
      </h2>
      <p className={lead}>
        3개월 앞의 설문 이득은 결과를 본 뒤 추가한 점검에서 나왔습니다. 그래서 <Term id="confirmatory">확증 검정</Term> 하나를 결과를 계산하기 전에 고정하고, 지금까지 한 번도 보지 않은 서울 {period}년 구간에서 <Term id="replication">재현</Term>되는지 물었습니다.
      </p>
      <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <Panel title={`C2: 서울 ${period}년 원점, 3개월 앞`} description={`${fmt.int(rep.r.c2_sample.rows)}개 구·월 행, 시험 ${c.months}개월. 기존 변수에 설문을 더한 S+ 와 설문 없는 F+ 비교`}>
          <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
            <Seal lines={rep.c2Pass ? ["재현됨"] : ["재현", "실패"]} label={rep.c2Pass ? "확증 검정 C2: 재현됨" : "확증 검정 C2: 재현되지 않음"} size="sm" press className="shrink-0 [--seal-size:5.5rem] sm:[--seal-size:6.25rem]" />
            <div className="min-w-0 flex-1">
              <DataTable
                caption="확증 검정 C2의 결과"
                rows={rows}
                columns={[
                  { key: "항목", label: "항목", className: "whitespace-nowrap" },
                  { key: "v", label: "값", align: "right", className: "tnum whitespace-nowrap font-semibold" },
                ]}
              />
            </div>
          </div>
          <p className="mt-3 text-xs text-muted">차이가 음수면 설문을 더한 모델이 덜 틀렸다는 뜻입니다. 확증 가족이 C2 하나라 Holm 보정 p는 단측 p와 같습니다.</p>
        </Panel>
        <Panel title="사전 등록한 검정이 왜 중요한가" description="초보자용 설명">
          <div className="space-y-3 text-sm leading-relaxed text-ink-2">
            <p>
              <strong className="text-ink">이미 본 답으로 만든 결론은 약합니다.</strong> 시험 결과를 본 뒤에 ‘이 점검도 해 보자’ 하면, 우연히 맞아 보이는 것만 골라내기 쉽습니다.
            </p>
            <p>
              <strong className="text-ink">미리 적어 둔 계획으로 안 본 기간을 시험합니다.</strong> 판정 기준과 방법을 결과 계산 전에 고정하고, 2020년대와 겹치지 않는 {period}년에서 같은 질문을 한 번 물었습니다. 기준을 나중에 바꿀 수 없으니 결과를 맞추는 일이 어렵습니다.
            </p>
          </div>
        </Panel>
      </div>
      <Panel className="mt-6" title="이 재현을 읽을 때 함께 볼 한계" description="연구 한계에 적힌 내용입니다. 재현됨이 ‘모든 것이 확인됨’은 아닙니다.">
        <ul className="grid gap-3 sm:grid-cols-2">
          <li className="rounded-lg border border-line bg-surface-2 p-3 text-sm text-ink-2">
            <strong className="block text-ink">의사 실시간 자료</strong>현재 시점의 KB·국토부 자료로 계산했습니다. 그때 실제로 공개된 값과 완전히 같지는 않습니다.
          </li>
          <li className="rounded-lg border border-line bg-surface-2 p-3 text-sm text-ink-2">
            <strong className="block text-ink">방향 적중률은 그대로</strong>
            F+와 S+ 모두 {fmt.share1(dir?.hit_rate)}, ‘항상 상승’ {fmt.share1(dir?.always_up_hit_rate)}과 같습니다. 오차는 줄었지만 방향을 더 잘 맞힌 것은 아닙니다.
          </li>
          <li className="rounded-lg border border-line bg-surface-2 p-3 text-sm text-ink-2">
            <strong className="block text-ink">서울만</strong>
            {rep.r.scope_note}
          </li>
          <li className="rounded-lg border border-line bg-surface-2 p-3 text-sm text-ink-2">
            <strong className="block text-ink">해마다 크기가 다름</strong>
            연도별로는 2017년 이득이 가장 작았습니다.
          </li>
        </ul>
        {rep.c2Limit && <p className="mt-3 text-xs text-muted">{rep.c2Limit}</p>}
      </Panel>
    </section>
  );
}

function PlaceboTable({ rep }: { rep: ReplicationSummary }) {
  return (
    <section className="mt-12" aria-labelledby="v2-placebo">
      <h2 id="v2-placebo" className={H2}>
        가짜 변수 200개 검사 <Badge tone="caution">탐색적</Badge>
      </h2>
      <p className={lead}>
        <Term id="arPlacebo">자기상관 가짜 변수</Term>는 실제 설문·뉴스처럼 ‘한 번 오르면 한동안 이어지는’ 성질(자기상관)을 그대로 가진 무작위 계열입니다. 진짜 변수를 이 가짜로 바꿔 {rep.draws}번 다시 학습해, 가짜가 진짜만큼 이득을 내는 일이 얼마나 흔한지 봤습니다.
      </p>
      <Panel className="mt-5" title="가짜가 진짜 이득을 넘은 횟수" description={`${rep.draws}번 중 횟수. 가짜 p는 (넘은 횟수 + 1) ÷ (${rep.draws} + 1)입니다.`}>
        <DataTable
          caption="강한 가짜 변수 검사 결과"
          rows={rep.placeboRows.map((x) => ({
            비교: x.label,
            h: `${x.horizon}개월`,
            real: x.wide.diff_b_minus_a_pp,
            n: x.narrow?.strong_placebo?.at_least_as_good,
            w: x.wide.strong_placebo?.at_least_as_good,
            p: x.wide.strong_placebo?.empirical_p,
            med: x.wide.strong_placebo?.placebo_median,
          }))}
          columns={[
            { key: "비교", label: "비교", className: "whitespace-nowrap font-semibold" },
            { key: "h", label: "예측 기간", className: "whitespace-nowrap" },
            { key: "real", label: "실제 차이(%p)", align: "right", render: (r) => fmt.pp3(r.real as number) },
            { key: "n", label: "넘은 횟수 · 사전 격자", align: "right", render: (r) => (r.n === undefined ? "—" : `${r.n}/${rep.draws}`) },
            { key: "w", label: "넘은 횟수 · 넓힌 격자", align: "right", render: (r) => `${r.w}/${rep.draws}` },
            { key: "p", label: "가짜 p", align: "right", render: (r) => fmt.p(r.p as number) },
            { key: "med", label: "가짜 차이 중앙값", align: "right", render: (r) => fmt.pp3(r.med as number) },
          ]}
        />
        <div className="mt-4 grid gap-4 border-t border-line pt-4 text-sm leading-relaxed text-ink-2 md:grid-cols-2">
          <p>
            <strong className="text-ink">읽는 법.</strong> 가짜 계열의 이득은 중앙값이 0 근처였고, 실제 이득을 넘은 횟수는 {rep.beatingAny.length === 0 ? "어느 비교에서도 0번" : `대부분 0번이고 많아야 ${rep.maxBeating}번`}이었습니다. 우연히 이어지는 흐름만으로는 이만한 이득이 나오기 어렵다는 뜻입니다.
          </p>
          {rep.beatingAny.length > 0 && (
            <p>
              <strong className="text-ink">예외.</strong> {rep.beatingAny.map((x) => x.label).join(", ")}는 넓힌 격자에서 가짜가 {rep.maxBeating}번 넘었습니다. 이 비교는 다음 절에서 구간이 0에 닿습니다.
            </p>
          )}
        </div>
      </Panel>
    </section>
  );
}

function WideAlpha({ rep }: { rep: ReplicationSummary }) {
  const rows: IntervalRow[] = rep.recomputes.flatMap((x) => {
    const unstable = !x.wide_grid.ci_95 || x.wide_grid.ci_95[1] >= 0;
    return [
      { label: `${x.label} · 사전 격자`, value: x.narrow_grid.diff_b_minus_a_pp, ci: x.narrow_grid.ci_95, tone: "muted" as const },
      { label: `${x.label} · 넓힌 격자`, sub: unstable ? "불안정" : undefined, value: x.wide_grid.diff_b_minus_a_pp, ci: x.wide_grid.ci_95, tone: unstable ? ("worse" as const) : ("emphasis" as const) },
    ];
  });
  return (
    <section className="mt-12" aria-labelledby="v2-wide">
      <h2 id="v2-wide" className={H2}>
        격자를 넓혀도 남는가 <Badge tone="caution">탐색적</Badge>
      </h2>
      <p className={lead}>
        릿지의 <Term id="ridge">α(규제 세기)</Term>는 정해 둔 후보 격자에서 고릅니다. 주 분석에서는 α가 격자의 맨 위 값에 자주 걸려, 후보를 더 넓혀도 결과가 같은지 다시 계산했습니다. 돌려본 설정이 결과를 좌우하지 않는지 보는 점검입니다.
      </p>
      <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <Panel title="사전 격자와 넓힌 격자의 이득" description="점은 B − A 오차 차이, 막대는 95% 구간입니다.">
          <IntervalPlot rows={rows} digits={3} ariaLabel="사전 격자와 넓힌 격자에서 다시 계산한 설문·뉴스 이득과 95% 구간" negativeLabel="B가 덜 틀림" positiveLabel="B가 더 틀림" />
        </Panel>
        <Panel title="비교별 결과" description="넓힌 격자 기준">
          <DataTable
            caption="넓힌 α 격자에서 다시 계산한 결과"
            rows={rep.recomputes.map((x) => {
              const w = x.wide_grid;
              const group = w.b;
              return {
                비교: x.label,
                d: w.diff_b_minus_a_pp,
                ci: w.ci_95,
                q: w.bh_q,
                hit: rep.upper(x.name, "original", group),
                stable: !!w.ci_95 && w.ci_95[1] < 0,
              };
            })}
            columns={[
              { key: "비교", label: "비교", className: "whitespace-nowrap font-semibold" },
              { key: "d", label: "차이(%p)", align: "right", render: (r) => fmt.pp3(r.d as number) },
              { key: "ci", label: "95% 구간", align: "right", className: "whitespace-nowrap", render: (r) => fmt.ci(r.ci as [number, number] | null, 3) },
              { key: "q", label: "BH q", align: "right", render: (r) => fmt.p(r.q as number) },
              { key: "hit", label: "사전 격자 상한에 닿은 비율", align: "right", render: (r) => fmt.share1(r.hit as number) },
              { key: "stable", label: "판정", render: (r) => <span className="seal-inline">{r.stable ? "남음" : "불안정"}</span> },
            ]}
            highlight={(r) => !r.stable}
          />
          <p className="mt-3 text-sm text-ink-2">
            격자를 넓히자 α가 상한에 닿는 일은 사라졌고, 구간이 0 밖에 머문 비교가 남았습니다. 그러나 §8 뉴스 3개월은 이득이 {fmt.pp3(rep.news3?.narrow_grid.diff_b_minus_a_pp)}에서 {fmt.pp3(rep.news3?.wide_grid.diff_b_minus_a_pp)}로 줄었고 구간이 0에 닿아 <strong className="text-ink">불안정</strong>으로 표시합니다. BH 보정은 통과했지만 구간이 0에 닿는 값은 확정으로 읽지 않습니다.
          </p>
        </Panel>
      </div>
    </section>
  );
}

function DeepLearning({ ext }: { ext: ExtensionSummary }) {
  const scores = [
    { 지표: "정확도", tf: ext.tf.accuracy, dl: ext.dl.accuracy, fmt: fmt.share1 },
    { 지표: "macro-F1", tf: ext.tf.macro_f1, dl: ext.dl.macro_f1, fmt: fmt.d3 },
    { 지표: "κ (우연 보정)", tf: ext.tf.cohen_kappa, dl: ext.dl.cohen_kappa, fmt: fmt.d3 },
  ];
  const idxRows = [
    { 이름: "N − F · 1개월", dl: ext.dlIdx.nf1, tf: ext.tfIdx.nf1, note: ext.n1Even ? "두 기간에 고르게" : "한 기간에 치우침" },
    { 이름: "N+ − F+ · 1개월", dl: ext.dlIdx.np1, tf: ext.tfIdx.np1, note: ext.np1Zero ? "0과 구별되지 않음" : "0 밖" },
    { 이름: "N+ − F+ · 3개월", dl: ext.dlIdx.np3, tf: ext.tfIdx.np3, note: ext.np3Late ? "이득 대부분 2022년 이후 (탐색적)" : "두 기간에 고르게" },
  ];
  const sub = (c?: StudyV2Run, k = "clean_2020_2021") => c?.subperiods?.[k];
  return (
    <section className="mt-12" aria-labelledby="v2-dl">
      <h2 id="v2-dl" className={H2}>
        더 좋은 뉴스 분류기(딥러닝) <Badge tone="caution">보조 · 탐색적</Badge>
      </h2>
      <p className={lead}>
        뉴스 방향을 맞히는 단순한 TF-IDF 대신, 한국어로 미리 학습된 {ext.model} 모델을 이 자료의 제목으로 <Term id="fineTuning" />해 같은 일을 시켰습니다. 이 Mac에서 직접 학습했고, 시험은 같은 2020년 이후 보류 표본 {fmt.int(ext.dl.n)}개로 했습니다.
      </p>
      <div className="mt-5 grid gap-6 lg:grid-cols-2">
        <Panel title="분류 성능: 딥러닝 대 TF-IDF" description="같은 보류 표본의 주석 라벨과 비교">
          <DataTable
            caption="딥러닝과 TF-IDF 분류기의 보류 표본 성능"
            rows={scores}
            columns={[
              { key: "지표", label: "지표", className: "whitespace-nowrap font-semibold" },
              { key: "tf", label: "TF-IDF", align: "right", render: (r) => (r.fmt as (v: number) => string)(r.tf as number) },
              { key: "dl", label: "딥러닝", align: "right", render: (r) => <span className="font-semibold">{(r.fmt as (v: number) => string)(r.dl as number)}</span> },
            ]}
          />
          <p className="mt-3 text-sm text-ink-2">
            이 점수는 <strong className="text-ink">주석자 라벨과의 일치도</strong>이지 사람 판단 기준의 정확도가 아닙니다. 2019년까지 학습에 쓴 제목의 점수는 학습 표본 안의 점수라 더 높고, 2020년 이후 점수만 표본 밖 성능입니다.
          </p>
          {ext.classifierLimit && <p className="mt-2 text-xs text-muted">{ext.classifierLimit}</p>}
        </Panel>
        <Panel title="딥러닝 지수로 다시 본 뉴스 이득" description="넓힌 α 격자, 오차 차이 B − A(%p)와 95% 구간">
          <DataTable
            caption="딥러닝 뉴스 지수의 이득과 두 기간 나눔"
            rows={idxRows.map((r) => ({ 이름: r.이름, d: r.dl?.diff_b_minus_a_pp, ci: r.dl?.ci_95, tf: r.tf?.diff_b_minus_a_pp, a: sub(r.dl), b: sub(r.dl, "exploratory_2022_on"), note: r.note }))}
            columns={[
              { key: "이름", label: "비교", className: "whitespace-nowrap font-semibold" },
              { key: "d", label: "딥러닝 차이", align: "right", render: (r) => fmt.pp3(r.d as number) },
              { key: "ci", label: "95% 구간", align: "right", className: "whitespace-nowrap", render: (r) => fmt.ci(r.ci as [number, number] | null, 3) },
              { key: "tf", label: "TF-IDF 차이", align: "right", render: (r) => fmt.pp3(r.tf as number) },
              { key: "a", label: "2020–21", align: "right", render: (r) => fmt.pp3(r.a as number) },
              { key: "b", label: "2022 이후", align: "right", render: (r) => fmt.pp3(r.b as number) },
            ]}
          />
          <ul className="mt-3 space-y-1 text-sm text-ink-2">
            {idxRows.map((r) => (
              <li key={r.이름}>
                <strong className="text-ink">{r.이름}</strong> — {r.note}
              </li>
            ))}
          </ul>
        </Panel>
      </div>
    </section>
  );
}

function Youtube({ yt, ytx }: { yt: YoutubeSummary; ytx: YoutubeExpandedSummary | null }) {
  const m = yt.m;
  const idxLabel = (c: StudyV2Run) => YT_INDEX_LABELS[c.index ?? ""] ?? c.index ?? "";
  return (
    <section className="mt-12" aria-labelledby="v2-yt">
      <h2 id="v2-yt" className={H2}>
        유튜브 (제목·설명란·댓글) {ytx?.noEffect ? <Badge tone="caution">탐색적 · 효과 없음(이 측정·설계 안에서)</Badge> : <Badge tone="caution">탐색적 · 검정력 낮음</Badge>}
      </h2>
      <p className={lead}>
        ‘부동산 전망’ 검색 결과의 선택 채널 영상 {fmt.int(m.videos)}개의 제목·설명란과 댓글 {fmt.int(m.comments_usable)}개로 월별 분위기 지수를 만들어, 설문 위에 더하면 3개월·1개월 앞 예측이 나아지는지 봤습니다. 자막은 쓰지 않았습니다.
      </p>
      <Panel className="mt-5" title={`비교 ${yt.rows.length}개 · 보정 뒤 유의한 것 ${yt.sig}개`} description="BH 보정은 이 여덟 비교를 한 묶음으로 했습니다. 오차 차이는 B − A(%p)입니다.">
        <DataTable
          caption="유튜브 지수 비교 결과"
          rows={yt.rows.map((c) => ({ c, 지수: idxLabel(c), 비교: pairLabel(c) }))}
          columns={[
            { key: "지수", label: "지수", className: "whitespace-nowrap font-semibold" },
            { key: "비교", label: "비교", className: "whitespace-nowrap" },
            { key: "h", label: "기간", render: (r) => `${(r.c as StudyV2Run).horizon}개월` },
            { key: "d", label: "차이", align: "right", render: (r) => fmt.pp3((r.c as StudyV2Run).diff_b_minus_a_pp) },
            { key: "ci", label: "95% 구간", align: "right", className: "whitespace-nowrap", render: (r) => fmt.ci((r.c as StudyV2Run).ci_95, 3) },
            { key: "p", label: "단측 p", align: "right", render: (r) => fmt.p((r.c as StudyV2Run).dm_one_sided_p) },
            { key: "pl", label: "가짜 p", align: "right", render: (r) => fmt.p((r.c as StudyV2Run).strong_placebo?.empirical_p) },
            { key: "q", label: "BH q", align: "right", render: (r) => fmt.p((r.c as StudyV2Run).bh_q) },
            { key: "ok", label: "판정", render: (r) => ((r.c as StudyV2Run).significant_fdr_10pct ? "유의" : "아님") },
          ]}
          maxHeight={420}
        />
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <Stat label="영상이 있는 달" value={`${m.title_coverage_from_origins.months_with_items}/${m.title_coverage_from_origins.months}`} note="2022년 이후 시험 구간" />
          <Stat label="월 영상 수 중앙값" value={`${fmt.int(m.title_coverage_from_origins.per_month_median)}개`} note={ytx?.noEffect ? "처음 표본: 검정력이 낮았음" : "그래서 검정력이 매우 낮음"} />
          <Stat label="가장 작은 BH q" value={fmt.p(yt.minQ)} note="기준 미달" />
        </div>
        <p className="mt-3 text-sm text-ink-2">
          ‘유의하지 않음’은 ‘효과가 없음’이 아닙니다. 영상이 달마다 한두 개뿐이라 작은 효과는 애초에 잡히지 않는 검정입니다. 관련도순 검색 결과라 무작위 표본도 아니므로, {ytx?.noEffect ? "이 처음 표본만으로는 도움이 된다고도 안 된다고도 말할 수 없었고, 아래에서 표본을 늘려 다시 시험했습니다." : "이 결과로는 유튜브가 집값 예측에 도움이 된다고도 안 된다고도 말할 수 없습니다."}
        </p>
      </Panel>
      {ytx && <YoutubeExpanded ytx={ytx} />}
    </section>
  );
}

function YoutubeExpanded({ ytx }: { ytx: YoutubeExpandedSummary }) {
  const { x, m } = ytx;
  const idxLabel = (c: StudyV2Run) => YT_INDEX_LABELS[c.index ?? ""] ?? c.index ?? "";
  return (
    <Panel
      className="mt-6"
      title={`표본을 늘려 다시 시험 (${YT_X_SECTION}, 탐색적)`}
      description={`공식 YouTube API만 사용, 영상 ${fmt.int(x.collection.videos_selected)}개. 처음 표본의 결과를 본 뒤 정한 확대라 탐색적입니다. BH 보정은 이 ${x.bh_family.length}개 비교만 한 묶음으로 했습니다.`}
    >
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="수집 영상" value={`${fmt.int(x.collection.videos_selected)}개`} note={`${fmt.int(x.collection.months)}개월 · 공식 API만`} />
        <Stat label="월 영상 수 중앙값 (2022년 이후)" value={`${fmt.int(m.count_distribution_from_origins.median)}개`} note={`처음 표본은 ${fmt.int(ytx.prevMedian)}개`} />
        <Stat label="설명란 지수의 월 중앙값" value={`${fmt.int(m.description_coverage_from_origins.per_month_median)}개`} note="빈 설명란·삭제 영상 제외" />
      </div>
      <div className="mt-4">
        <DataTable
          caption="확대 표본 유튜브 지수 비교 결과"
          rows={ytx.rows.map((c) => ({ c, 지수: idxLabel(c), 비교: pairLabel(c) }))}
          columns={[
            { key: "지수", label: "지수", className: "whitespace-nowrap font-semibold" },
            { key: "비교", label: "비교", className: "whitespace-nowrap" },
            { key: "h", label: "기간", render: (r) => `${(r.c as StudyV2Run).horizon}개월` },
            { key: "d", label: "차이", align: "right", render: (r) => fmt.pp3((r.c as StudyV2Run).diff_b_minus_a_pp) },
            { key: "ci", label: "95% 구간", align: "right", className: "whitespace-nowrap", render: (r) => fmt.ci((r.c as StudyV2Run).ci_95, 3) },
            { key: "p", label: "단측 p", align: "right", render: (r) => fmt.p((r.c as StudyV2Run).dm_one_sided_p) },
            { key: "pl", label: "가짜 p", align: "right", render: (r) => fmt.p((r.c as StudyV2Run).strong_placebo?.empirical_p) },
            { key: "q", label: "BH q", align: "right", render: (r) => fmt.p((r.c as StudyV2Run).bh_q) },
          ]}
        />
      </div>
      <p className="mt-3 text-sm text-ink-2">차이는 B − A(%p)이며 양수는 유튜브 지수를 더한 쪽의 오차가 크다는 뜻입니다. 단측 p는 ‘더해서 나아졌는가’를 묻는 값이라 1에 가까울수록 나아지지 않았다는 뜻입니다.</p>
      <div className="mt-4 rounded-xl border border-line-strong p-4" role="note">
        {ytx.noEffect ? (
          <p className="text-sm text-ink">
            <strong>결론: 판단 불가에서 ‘효과 없음(이 측정·설계 안에서)’으로 바뀝니다.</strong> 3개월 앞에서는 이득이 없었고, 1개월 앞에서는 제목·설명란 지수 모두 구간이 0보다 위에 있어 오히려 오차가 유의하게 커졌습니다. 보정 뒤 이득으로 인정된 비교는 {ytx.sig}개입니다.
          </p>
        ) : (
          <p className="text-sm text-ink">확대 표본에서도 결론이 뚜렷하게 바뀌지 않아 처음 판정을 유지합니다.</p>
        )}
        <p className="mt-2 text-sm text-ink-2">
          한계: 검색은 게시일순으로 월마다 최신 {fmt.int(m.count_distribution_from_origins.max)}개까지만 받으므로, 영상이 많은 달은 월말 쪽 영상이 더 많이 들어와 표본이 월말로 치우칩니다. 검색 결과는 확률 표본이 아니고, 제목·설명란 지수라는 이 측정과 이 모형 안에서의 결론입니다.
        </p>
      </div>
    </Panel>
  );
}

/* ================= 5. other results: Q2b, Q3, districts ================= */

function SideResults({ s }: { s: V2Summary }) {
  const price = s.price;
  return (
    <section className="mt-12" aria-labelledby="v2-side">
      <h2 id="v2-side" className={H2}>
        함께 본 것: 뉴스 대 설문, 구별 차이 <Badge tone="caution">탐색적</Badge>
      </h2>
      <div className="mt-5 grid gap-6 lg:grid-cols-2">
        <Panel title="뉴스는 설문이 모르는 것을 알려 주나 (Q2b)" description="설문(S) 위에 뉴스까지 더한 SN − S. 설문이 이미 담은 정보 밖의 몫이 있는지 봅니다.">
          <DataTable
            caption="설문 위에 뉴스를 더한 Q2b"
            rows={s.q2b.map((c) => ({ h: `${c.horizon}개월`, d: c.diff_b_minus_a_pp, ci: c.ci_95, dm: c.dm_absolute.p_value, q: c.bh_q }))}
            columns={[
              { key: "h", label: "예측 기간", className: "whitespace-nowrap" },
              { key: "d", label: "SN − S(%p)", align: "right", render: (r) => fmt.pp3(r.d as number) },
              { key: "ci", label: "95% 구간", align: "right", className: "whitespace-nowrap", render: (r) => fmt.ci(r.ci as [number, number] | null, 3) },
              { key: "q", label: "보정 q", align: "right", render: (r) => fmt.p(r.q as number) },
            ]}
          />
          <p className="mt-3 text-sm text-ink-2">세 기간 모두 구간이 0을 걸칩니다. 뉴스가 설문 위에 더하는 몫은 확인되지 않았고, 뉴스가 낸 이득은 설문과 겹치는 부분으로 읽습니다.</p>
        </Panel>

        <Panel title="뉴스 논조는 KB 심리를 따라가나 (Q3)" description={`월별 상관, ${price.months}. 자기상관을 반영한 유효 표본으로 p를 구했습니다.`}>
          <DataTable
            caption="뉴스 방향 지수와 KB 설문 항목의 상관"
            rows={s.q3.map((x) => ({ 항목: x.label, r: x.level.r, ne: x.level.n_effective, q: x.bh_q_level, rc: x.change.r }))}
            columns={[
              { key: "항목", label: "KB 설문 항목", className: "whitespace-nowrap" },
              { key: "r", label: "수준 r", align: "right", render: (r) => fmt.d2(r.r as number) },
              { key: "ne", label: "유효 표본", align: "right", render: (r) => fmt.d1(r.ne as number) },
              { key: "q", label: "보정 q", align: "right", render: (r) => fmt.p(r.q as number) },
              { key: "rc", label: "변화 r", align: "right", render: (r) => fmt.d2(r.rc as number) },
            ]}
            highlight={(r) => r.항목 === price.label}
          />
          <p className="mt-3 text-sm text-ink-2">
            뉴스 논조는 KB의 매매가격 전망과 가장 뚜렷하게 함께 움직였습니다(r {fmt.d2(price.level.r)}). 뉴스가 사람들의 가격 기대를 어느 정도 담고 있다는 뜻이지, 집값을 앞선다는 뜻은 아닙니다.
          </p>
        </Panel>
      </div>

      <Panel className="mt-6" title="구별 차이는 안정적이지 않았다" description={`1개월 앞 · 시험 기간을 ${s.districts.Q1.first_half}와 ${s.districts.Q1.second_half}로 나눠 구별 순위를 비교`}>
        <DataTable
          caption="구별 이득의 전반기·후반기 안정성"
          rows={[
            { 질문: "Q1 설문", d: s.districts.Q1 },
            { 질문: "Q2 뉴스", d: s.districts.Q2 },
          ].map((r) => ({
            질문: r.질문,
            imp: r.d.districts_improving,
            tot: r.d.districts.length,
            ex: r.d.districts_ci_excludes_zero_improving,
            fdr: r.d.districts_fdr_10pct,
            rho: r.d.stability_spearman,
            p: r.d.stability_perm_p_one_sided,
            pl: r.d.placebo_share_at_least_real,
          }))}
          columns={[
            { key: "질문", label: "질문", className: "whitespace-nowrap font-semibold" },
            { key: "imp", label: "나아진 구", align: "right", render: (r) => `${r.imp}/${r.tot}곳` },
            { key: "ex", label: "구간이 0 밖", align: "right", render: (r) => `${r.ex}곳` },
            { key: "fdr", label: "FDR 10% 통과", align: "right", render: (r) => `${r.fdr}곳` },
            { key: "rho", label: "전·후반 순위 ρ", align: "right", render: (r) => fmt.signed2(r.rho as number) },
            { key: "p", label: "순열 p", align: "right", render: (r) => fmt.p(r.p as number) },
            { key: "pl", label: "가짜 뉴스가 더 안정", align: "right", render: (r) => fmt.share1(r.pl as number) },
          ]}
        />
        <p className="mt-3 text-sm text-ink-2">
          대부분의 구에서 오차가 줄어 보이지만, 앞 절반에서 이득이 큰 구가 뒤 절반에서도 큰 것은 아닙니다(순위 상관이 0 근처이거나 음수). 구별로 어디가 더 낫다는 말은 하지 않습니다.
        </p>
      </Panel>
    </section>
  );
}

/* ================= details ================= */

function Details({ s }: { s: V2Summary }) {
  const lv = (h: number) => s.levels[String(h)] ?? [];
  const pick = (h: number, model: string, group: string) => lv(h).find((x) => x.model === model && x.feature_group === group)?.mae_pp;
  const levelRows = [
    { 모델: "구 평균(기준선)", m: "gu_mean", g: "baseline" },
    { 모델: "릿지 F", m: "ridge", g: "F" },
    { 모델: "릿지 S (설문)", m: "ridge", g: "S" },
    { 모델: "릿지 N (뉴스)", m: "ridge", g: "N" },
    { 모델: "릿지 SN", m: "ridge", g: "SN" },
  ].map((r) => ({ 모델: r.모델, h1: pick(1, r.m, r.g), h3: pick(3, r.m, r.g), h6: pick(6, r.m, r.g) }));
  const g0 = s.s.f_vs_g0;
  return (
    <section className="mt-10" aria-labelledby="v2-details">
      <h2 id="v2-details" className="sr-only">
        연구 v2의 설계와 한계
      </h2>
      <Disclosure title="변수군과 비교 기준">
        <dl className="grid gap-x-8 gap-y-2 text-sm md:grid-cols-2">
          {Object.entries(s.s.design.groups).map(([k, v]) => (
            <div key={k} className="min-w-0 border-l-2 border-accent/50 pl-3">
              <dt className="font-semibold text-ink">{V2_GROUP_LABELS[k] ?? k}</dt>
              <dd className="text-ink-2">{v}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-3 text-xs text-muted">비교 기준선: {s.s.design.baselines.join(", ")}.</p>
      </Disclosure>
      <Disclosure title="수준 비교: 기준선·릿지 F·설문·뉴스의 평균 절대 오차(%p)">
        <DataTable
          caption="예측 기간별 모델 평균 절대 오차"
          rows={levelRows}
          columns={[
            { key: "모델", label: "모델", className: "whitespace-nowrap" },
            ...V2_HORIZONS.map((h) => ({ key: `h${h}`, label: `${h}개월`, align: "right" as const, render: (r: Record<string, unknown>) => fmt.d3(r[`h${h}`] as number) })),
          ]}
        />
        <p className="mt-3 text-xs text-muted">
          F가 G0(구 수익률만)보다 낫다는 차이는 {V2_HORIZONS.map((h) => `${h}개월 ${fmt.pp3(g0[String(h)].diff_b_minus_a_pp)}`).join(", ")}입니다.
        </p>
      </Disclosure>
      <Disclosure title="설계상 달라진 점과 한계">
        <ul className="list-disc space-y-2 pl-5 text-sm text-ink-2 marker:text-muted">
          {s.s.deviations.map((t) => (
            <li key={t}>{t}</li>
          ))}
          {s.s.limitations.map((t) => (
            <li key={t}>{t}</li>
          ))}
        </ul>
      </Disclosure>
      <p className="mt-3 text-xs text-muted">
        v2의 주 결과(1개월 앞 Q1·Q2)는 결과를 보기 전에 등록했고, 그 밖의 분석은 모두 탐색적입니다. 하위 기간으로 나누면 Q1은 2020~2021년 {fmt.pp3(s.q.Q1.subperiods?.clean_2020_2021)}, 2022년 이후(v1에서 이미 본 기간) {fmt.pp3(s.q.Q1.subperiods?.exploratory_2022_on)}입니다. KB 원 지수 값과 기사 제목은 싣지 않습니다. 3개월의 이득은 새 기간 자료로 다시 확인하기 전에는 결론으로 쓰지 않습니다.
      </p>
    </section>
  );
}
