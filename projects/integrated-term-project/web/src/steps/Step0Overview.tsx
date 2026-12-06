import type { ReactNode } from "react";
import { Caveat, Panel, Takeaways } from "@/components/common";
import { Term } from "@/components/easy";
import { SeoulCover } from "@/components/SeoulCover";
import { StepHeader } from "@/components/Shell";
import { FirstVisitGuide } from "@/sections/FirstVisitGuide";
import { useWorkbench } from "@/lib/context";
import { panelQuality } from "@/lib/derived";
import { fmt, monthLabel } from "@/lib/format";

const RQS: { id: string; question: string; hypothesis: string; method: ReactNode; criterion: ReactNode; step: number }[] = [
  {
    id: "RQ1",
    question: "뉴스 논조가 낙관적이던 시점과 비관적이던 시점에 매수한 경우, 이후 2년 가격 변동률이 다른가?",
    hypothesis: "두 집단의 평균 2년 변동률이 다르다.",
    method: (
      <>
        <Term id="welch" />, 평균 차이 <Term id="ci">95% 신뢰구간</Term>
      </>
    ),
    criterion: (
      <>
        α = 0.05, <Term id="cohensD">효과크기 d</Term> ≥ 0.2
      </>
    ),
    step: 5,
  },
  {
    id: "RQ2",
    question: "가격·전세가율·금리만 쓴 예측에 뉴스·유튜브 여론 변수를 더하면 오차가 줄어드는가?",
    hypothesis: "여론 변수를 추가한 모델의 MAE가 더 낮다.",
    method: (
      <>
        추가 전후 <Term id="mae" /> 차이의 <Term id="blockBootstrap" /> 95% 신뢰구간
      </>
    ),
    criterion: "신뢰구간 상한 < 0 (구간 전체가 ‘오차 감소’ 쪽)",
    step: 6,
  },
  {
    id: "RQ3",
    question: "뉴스와 가격의 관계는 구 유형마다 다른가?",
    hypothesis: "구 유형에 따라 뉴스 변수의 계수와 예측 오차가 다르다.",
    method: (
      <>
        유형별 회귀계수 비교, 유형 × 뉴스 <Term id="interaction" /> 검정
      </>
    ),
    criterion: "α = 0.05",
    step: 7,
  },
];

export function Step0Overview() {
  const { bundle, panel } = useWorkbench();
  const q = panelQuality(panel);
  return (
    <>
      <StepHeader n={0} aside={<SeoulCover />}>
        <p className="mt-6 max-w-[64ch] text-base text-ink-2">
          서울에서 집을 구하는 신혼부부가 관심 구의 아파트를 지금 매수할지, 전세로 2년 거주한 뒤 매수할지 정하도록 실거래가·금리·부동산 뉴스·유튜브 댓글로
          구별 2년 뒤 매매가격 변동률을 예측할 수 있는지 과거 자료로 검증했습니다.
        </p>
      </StepHeader>

      <FirstVisitGuide />

      <Takeaways
        items={[
          {
            figure: `${q.districts}개 구 × ${q.months}개월`,
            text: `${monthLabel(q.first)}–${monthLabel(q.last)} 서울 전 자치구를 같은 구·월 축으로 연결했습니다.`,
            source: "구·월 패널",
          },
          {
            figure: "24개월 뒤 변동률",
            text: "목표 변수는 예측 시점 구별 중위 면적당 매매가격 대비 24개월 뒤 값의 변화율(%)입니다.",
            source: "기획안 §2.4",
          },
          {
            figure: "지금 매수 vs 전세 2년",
            text: "전세 계약이 2년이라 선택지를 두 가지로 좁혔고, 매수가 더 드는 비용과 2년 상승분을 비교합니다.",
            source: "기획안 §2.1",
          },
          {
            figure: "회고 분석",
            text: "2026년에 받은 현재 snapshot으로 과거를 되짚은 연구입니다. 미래 가격 보장이나 매수 권고가 아닙니다.",
            source: "실행 기록 공지",
          },
        ]}
      />

      <div className="mt-8 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)]">
        <Panel title="의사결정자와 활용 장면">
          <dl className="space-y-4 text-sm">
            {[
              ["의사결정자", "서울에서 집을 구하는 신혼부부"],
              ["결정하는 것", "관심 구 아파트를 지금 매수할지, 전세로 2년 거주한 뒤 매수할지"],
              ["결정 주기", "매수 준비 기간 동안 월 1회 점검"],
              ["바뀌는 행동", "유튜브·주변 의견·불안감 대신, 구별 2년 뒤 변동률과 매수·전세 비용 차이를 비교해 정한다"],
            ].map(([k, v]) => (
              <div key={k}>
                <dt className="text-xs text-muted">{k}</dt>
                <dd className="mt-0.5 text-base text-ink">{v}</dd>
              </div>
            ))}
          </dl>
        </Panel>

        <Panel title="KPI와 문제 유형">
          <dl className="grid gap-4 text-sm sm:grid-cols-2">
            <div className="sm:col-span-2">
              <dt className="text-xs text-muted">비즈니스 KPI</dt>
              <dd className="mt-0.5 text-base text-ink">
                과거 시점에 모델 판단대로 매수·전세를 정했을 때의 2년 뒤 결과가 ‘전세가율이 높으면 매수’라는 통념보다 좋다 (사후 검증).
              </dd>
            </div>
            <div>
              <dt className="text-xs text-muted">분석 지표</dt>
              <dd className="mt-0.5 text-ink">
                2년 변동률 예측 <Term id="mae" />, 매수 유리 판정 <Term id="precision" />
              </dd>
            </div>
            <div>
              <dt className="text-xs text-muted">문제 유형</dt>
              <dd className="mt-0.5 text-ink">회귀 (예측값을 비용 기준과 비교해 매수 유리 여부로 변환)</dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-xs text-muted">성공 기준</dt>
              <dd className="mt-0.5 text-ink">
                <Term id="ensemble" /> MAE가 <Term id="linearRegression" />보다 낮고, 여론 변수를 더했을 때 MAE 차이의 95% 신뢰구간이 0을 포함하지 않는다.
              </dd>
            </div>
          </dl>
        </Panel>
      </div>

      <section className="mt-10" aria-labelledby="rq-title">
        <h2 id="rq-title" className="text-xl font-semibold tracking-[-0.015em] text-ink">
          연구 질문과 사전 가설
        </h2>
        <p className="mt-1 text-sm text-ink-2">
          결과를 보기 전에 기획안에 고정한 판단 기준입니다(<Term id="preregistration" />). 결론 단계에서 이 기준으로 되돌아옵니다.
        </p>
        <ol className="mt-4 grid gap-4 lg:grid-cols-3">
          {RQS.map((rq) => (
            <li key={rq.id} className="flex min-w-0 flex-col rounded-2xl border border-line-strong bg-surface p-5">
              <p className="flex items-baseline justify-between gap-2">
                <span className="font-serif text-xl font-bold text-accent">{rq.id}</span>
                <a href={`#/step/${rq.step}`} className="text-xs text-muted underline-offset-2 hover:text-ink hover:underline">
                  {rq.step}단계에서 검증
                </a>
              </p>
              <p className="mt-2 text-base font-medium leading-snug text-ink">{rq.question}</p>
              <dl className="mt-4 space-y-2 border-t border-line pt-3 text-sm">
                <div>
                  <dt className="text-xs text-muted">가설 H1</dt>
                  <dd className="text-ink-2">{rq.hypothesis}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted">검증 방법</dt>
                  <dd className="text-ink-2">{rq.method}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted">판단 기준</dt>
                  <dd className="font-medium text-ink">{rq.criterion}</dd>
                </div>
              </dl>
            </li>
          ))}
        </ol>
      </section>

      <div className="mt-8 grid gap-3 md:grid-cols-2">
        <Caveat title="연구 무결성 원칙">
          {bundle.run.notice} 결과는 과거 시점의 회고 분석이며 매수 권고가 아닙니다. 특정 구를 ‘매수 불리’로 낙인찍지 않도록 지도에는 실제 관측값만 표시합니다.
        </Caveat>
        <Caveat tone="info" title="이 발표의 실행 기록">
          실행 <code className="font-semibold">{bundle.run.run_id}</code> · 자료 기준 {String(bundle.run.data_as_of ?? "").slice(0, 10)} · 패널{" "}
          {fmt.int(bundle.run.row_count ?? q.rows)}행. 모든 수치는 공개 패키지(public_artifacts/current)에서 계산했습니다.
        </Caveat>
      </div>
    </>
  );
}
