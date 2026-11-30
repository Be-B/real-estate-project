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
import type { StudyV2Comparison } from "@/lib/data";
import { fmt } from "@/lib/format";
import { classifierHoldout, horizonSeals, pairLabel, pairNote, passes, relChange, studyV2Summary, V2_GROUP_LABELS, V2_HORIZONS, type V2Summary } from "@/lib/studyV2";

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
  const { q, verdict } = s;
  const s3 = s.rob3Gains.filter((c) => c.b === "S+" || c.b === "N+");
  const s3Rel = s3.map((c) => Math.abs(relChange(c)));

  return (
    <>
      <StepHeader n={10} />
      <Takeaways
        items={[
          {
            figure: `1개월 · 오차 ${rangeText(relChange(q.Q2), relChange(q.Q1))} 감소`,
            text: `설문(S − F)과 뉴스(N − F)를 더하면 ${s.months}개월 시험에서 오차가 줄었고 Holm 보정 뒤에도 유의했습니다(보정 p ${fmt.p(q.Q1.holm_p)}, ${fmt.p(q.Q2.holm_p)}). 다만 줄어든 폭이 사전에 계산한 최소 탐지 효과와 같은 크기였습니다.`,
            source: "연구 v2 · 사전 등록 주 결과 Q1·Q2",
          },
          {
            figure: `주간 가격 한 줄 · 오차 ${pctAbs(relChange(s.fPlus1))} 감소`,
            text: `설문 조사 뒤 월말까지 이미 공개된 KB 주간 가격 변화(F+)를 더하자 F의 오차가 약 ${pctAbs(relChange(s.fPlus1))} 줄었고, 그 위에서는 설문·뉴스의 1개월 이득이 유의하지 않았습니다(보정 q ${fmt.p(s.sPlus1.bh_q)}, ${fmt.p(s.nPlus1.bh_q)}).`,
            source: "연구 v2 · §8 정보 시점 점검(탐색적)",
          },
          {
            figure: `3개월 · 이득 ${rangeText(s3Rel[0], s3Rel[1])} 유지`,
            text: `3개월 앞에서는 주간 가격을 통제하고, 설문 이전 기사만 쓰고, 가격 보도 제목을 빼도 설문과 뉴스의 이득이 남았습니다. 결과를 본 뒤 추가한 점검 ${s.rob3.length}개가 모두 BH 기준을 통과했습니다(탐색적).`,
            source: "연구 v2 · §8 강건성 · 3개월",
          },
          {
            figure: "6개월 · 이득 없음",
            text: `6개월 앞 비교 ${s.ridge6.length}개는 어느 것도 보정 뒤 유의하지 않았습니다. 뉴스를 설문 위에 더한 Q2b도 1·3·6개월 모두 이득이 없었습니다.`,
            source: "연구 v2 · 2차 비교 · BH 10%",
          },
        ]}
      />

      <WhyV2 s={s} />
      <PrimaryResults s={s} />
      <TimingTwist s={s} />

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
