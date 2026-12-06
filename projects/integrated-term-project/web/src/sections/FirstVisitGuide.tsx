import { BookOpen, Compass, Maximize2, MousePointerClick } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useLocation } from "react-router";
import { Term } from "@/components/easy";

/** The whole project in five stations, consistent with docs/presentation-guide.md's thesis. */
const STORY: { label: string; text: ReactNode; step: number }[] = [
  { label: "질문", text: "신혼부부의 ‘지금 매수 vs 전세 2년 뒤 매수’ 결정에 뉴스·여론이 도움이 될까?", step: 0 },
  { label: "자료", text: "실거래가·기준금리·뉴스 제목·유튜브 댓글을 서울의 구 × 월 단위로 한 표에 모았다.", step: 1 },
  {
    label: "방법",
    text: (
      <>
        미래 정보가 새지 않게 시간 순서로 나눠 시험하고(<Term id="holdout" />), 결과를 보기 전에 판단 기준을 고정했다.
      </>
    ),
    step: 6,
  },
  {
    label: "결과",
    text: (
      <>
        뉴스를 여러 방법으로 재도 쓸 만한 예측 이득이 생겼다는 근거가 없었고, <Term id="baseline">과거 평균</Term>조차 안정적으로 이기는 모델이 없었다.
      </>
    ),
    step: 6,
  },
  {
    label: "교훈",
    text: (
      <>
        ‘효과 없음’도 <Term id="effectBound" />과 함께 크기로, 정직하게 말할 수 있다.
      </>
    ),
    step: 9,
  },
];

function Kbd({ children }: { children: ReactNode }) {
  return <kbd className="tnum inline-grid min-w-6 place-items-center rounded-md border border-line-strong bg-surface px-1.5 py-px text-xs font-semibold text-ink shadow-[0_1px_0_var(--line-strong)]">{children}</kbd>;
}

export function FirstVisitGuide() {
  const { search } = useLocation();
  const keep = (() => {
    const p = new URLSearchParams(search);
    p.delete("present");
    const s = p.toString();
    return s ? `?${s}` : "";
  })();
  return (
    <section aria-labelledby="first-visit" className="mb-8 overflow-hidden rounded-2xl border border-line-strong bg-surface">
      <div className="flex flex-wrap items-center gap-2 border-b border-line bg-surface-2 px-4 py-3 sm:px-6">
        <span className="rounded-md bg-accent px-2.5 py-1 text-xs font-bold text-accent-ink">처음 보시나요?</span>
        <h2 id="first-visit" className="text-base font-semibold text-ink">
          이 웹을 보는 법
        </h2>
      </div>
      <div className="grid gap-px bg-line lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)]">
        <div className="bg-surface px-4 py-5 sm:px-6">
          <h3 className="text-sm font-semibold text-ink">움직이는 법</h3>
          <ul className="mt-3 space-y-3 text-sm text-ink-2">
            <li className="flex items-start gap-3">
              <span className="flex shrink-0 items-start gap-1 pt-px">
                <Kbd>←</Kbd>
                <Kbd>→</Kbd>
              </span>
              <span>이전·다음 단계로 갑니다. 0단계(질문)부터 9단계(결론)까지, 이어서 10단계(연구 v2)가 발표 순서대로 이어집니다. 왼쪽(휴대폰은 위쪽) 노선도 번호를 눌러도 됩니다.</span>
            </li>
            <li className="flex items-start gap-3">
              <span className="flex shrink-0 items-start gap-1 pt-px">
                <Kbd>F</Kbd>
                <Kbd>Esc</Kbd>
              </span>
              <span>
                <Maximize2 className="mr-1 inline size-3.5 align-[-0.1em] text-accent" aria-hidden />
                <strong className="font-semibold text-ink">발표 모드</strong>를 켜고 끕니다. 글씨가 커지고 메뉴가 숨어 슬라이드처럼 보입니다.
              </span>
            </li>
            <li className="flex items-start gap-3">
              <Compass className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
              <span>
                <Link to={`/explore/market${keep}`} className="font-semibold text-ink underline decoration-line-strong underline-offset-4 hover:decoration-accent">
                  탐색 모드
                </Link>
                는 관심 구와 기간을 골라 자료를 직접 살펴보는 화면입니다. 질의응답 때 씁니다.
              </span>
            </li>
            <li className="flex items-start gap-3">
              <MousePointerClick className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
              <span>
                <span className="text-ink underline decoration-accent decoration-dotted decoration-[1.5px] underline-offset-[0.22em]">점선 밑줄</span> 용어는 마우스를 올리거나 누르면 짧은 뜻이 나옵니다.
                단계마다 맨 위의 <strong className="font-semibold text-ink">쉽게 말하면</strong> 요약과 그래프 옆 <strong className="font-semibold text-ink">이 그래프 읽는 법</strong>을 먼저 읽고,
                방법이 궁금하면 <strong className="font-semibold text-ink">왜 이렇게 했나요?</strong>를 펼치세요.
              </span>
            </li>
            <li className="flex items-start gap-3">
              <BookOpen className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
              <span>
                모든 용어는{" "}
                <Link to={`/glossary${keep}`} className="font-semibold text-ink underline decoration-line-strong underline-offset-4 hover:decoration-accent">
                  용어 사전
                </Link>
                에 일상 예시와 함께 모아 두었습니다.
              </span>
            </li>
          </ul>
        </div>
        <div className="bg-surface px-4 py-5 sm:px-6">
          <h3 className="text-sm font-semibold text-ink">다섯 줄로 보는 프로젝트</h3>
          <ol className="relative mt-3">
            {STORY.map((s, i) => (
              <li key={s.label} className="relative flex gap-3 pb-3.5 last:pb-0">
                {i < STORY.length - 1 && <span aria-hidden className="absolute left-[0.6rem] top-6 h-[calc(100%-1.1rem)] w-px -translate-x-1/2 bg-line-strong" />}
                <span aria-hidden className="tnum relative z-[1] mt-0.5 grid size-[1.25rem] shrink-0 place-items-center rounded-sm border border-accent bg-surface font-serif text-[0.7rem] font-bold text-accent">{i + 1}</span>
                <div className="min-w-0">
                  <p className="flex items-baseline gap-2">
                    <span className="text-sm font-bold text-accent">{s.label}</span>
                    <Link to={`/step/${s.step}${search}`} className="text-2xs text-muted underline-offset-2 hover:text-ink hover:underline">
                      {s.step}단계
                    </Link>
                  </p>
                  <p className="text-sm leading-relaxed text-ink">{s.text}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}
