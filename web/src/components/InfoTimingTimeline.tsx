import { cn } from "@/lib/utils";

/**
 * Beginner graphic for "정보 시점 효과": KB 설문(15일) → 월말 원점 → 다음 달 15일.
 * The forecast target is the move from the 15th to the next 15th; at the month-end
 * origin its first half has already happened and its weekly prices are public.
 * Horizontal from sm up, a vertical ledger on phones. Pure markup, no numbers.
 */
export function InfoTimingTimeline({ className }: { className?: string }) {
  return (
    <figure className={cn("min-w-0", className)}>
      <figcaption className="sr-only">
        한 달 앞 예측의 시간 순서. 매달 15일 무렵 KB 설문을 조사하고, 월말에 예측을 시작하며, 다음 달 15일의 가격이 정답입니다. 15일에서 월말까지는 예측을 시작하기 전에 이미 지난 구간입니다.
      </figcaption>

      {/* the quantity being predicted spans both segments */}
      <div className="mb-2 hidden items-center gap-2 text-xs font-semibold text-ink-2 sm:flex" aria-hidden>
        <span className="h-3 w-px bg-ink-2" />
        <span className="h-px flex-1 bg-ink-2" />
        <span className="shrink-0 px-1">맞혀야 하는 값 · 15일 가격에서 다음 달 15일 가격까지의 변화</span>
        <span className="h-px flex-1 bg-ink-2" />
        <span className="h-3 w-px bg-ink-2" />
      </div>

      <ol className="grid grid-cols-[2.25rem_minmax(0,1fr)] gap-x-3 sm:grid-cols-[auto_minmax(0,1fr)_auto_minmax(0,1fr)_auto] sm:gap-x-0">
        <Node n="①" title="15일" sub="KB 설문 조사" note="심리 점수(매수우위·가격 전망)가 이 무렵 정해집니다" />
        <Span kind="known" title="이미 지난 앞 절반" note="월말에는 이 구간의 주간 가격이 모두 공개된 뒤입니다" />
        <Node n="②" title="월말" sub="예측 출발(원점)" note="여기서 한 달 뒤를 맞힙니다. 뉴스는 월말까지 모읍니다" accent />
        <Span kind="open" title="아직 모르는 뒤 절반" note="진짜 미래는 이 구간뿐입니다" />
        <Node n="③" title="다음 달 15일" sub="정답 기준" note="이 날의 가격지수가 정답입니다" last />
      </ol>
    </figure>
  );
}

function Node({ n, title, sub, note, accent, last }: { n: string; title: string; sub: string; note: string; accent?: boolean; last?: boolean }) {
  return (
    <li className="contents">
      <div className="relative flex justify-center sm:hidden" aria-hidden>
        <span className={cn("z-10 grid size-9 place-items-center rounded-full border-2 bg-surface font-serif text-sm font-bold", accent ? "border-accent text-accent" : "border-line-strong text-ink-2")}>{n}</span>
      </div>
      <div className="min-w-0 pb-1 sm:flex sm:w-[9.5rem] sm:flex-col sm:items-center sm:text-center lg:w-44">
        <span
          aria-hidden
          className={cn(
            "mb-2 hidden size-9 shrink-0 place-items-center rounded-full border-2 bg-surface font-serif text-sm font-bold sm:grid",
            accent ? "border-accent bg-accent text-accent-ink" : "border-line-strong text-ink-2",
          )}
        >
          {n}
        </span>
        <p className="font-serif text-lg font-semibold leading-tight text-ink">{title}</p>
        <p className={cn("text-sm font-semibold", accent ? "text-accent" : "text-ink-2")}>{sub}</p>
        <p className="mt-1 text-xs leading-snug text-muted sm:max-w-[16ch] lg:max-w-[20ch]">{note}</p>
        {last && <span className="sr-only">끝</span>}
      </div>
    </li>
  );
}

function Span({ kind, title, note }: { kind: "known" | "open"; title: string; note: string }) {
  const known = kind === "known";
  return (
    <li className="contents">
      {/* phone: vertical rail segment */}
      <div className="flex justify-center sm:hidden" aria-hidden>
        <span className={cn("my-1 w-1.5 rounded-full", known ? "bg-accent/70" : "border border-dashed border-line-strong bg-surface-2")} />
      </div>
      <div className="min-w-0 py-2 sm:pt-[0.55rem] sm:pb-0">
        <div
          aria-hidden
          className={cn(
            "mb-2 hidden h-5 rounded-sm sm:block",
            known ? "border border-accent/60 bg-[repeating-linear-gradient(135deg,var(--accent-soft)_0_6px,transparent_6px_12px)]" : "border border-dashed border-line-strong bg-surface-2",
          )}
        />
        <p className={cn("text-sm font-semibold", known ? "text-accent" : "text-ink-2")}>{title}</p>
        <p className="text-xs leading-snug text-muted">{note}</p>
      </div>
    </li>
  );
}
