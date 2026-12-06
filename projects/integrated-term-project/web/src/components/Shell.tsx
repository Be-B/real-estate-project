import { BookOpen, ChevronLeft, ChevronRight, Maximize2, Minimize2, Moon, Sun } from "lucide-react";
import { useCallback, useEffect, useRef, type ReactNode } from "react";
import { Link, useLocation, useNavigate, useParams as useRouteParams } from "react-router";
import { EasySummaryBox } from "@/components/easy";
import { StepVerdictMark } from "@/components/Seal";
import { Button } from "@/components/ui/button";
import { useWorkbench } from "@/lib/context";
import { useParam } from "@/lib/state";
import { clampStep, LAST_STEP, STEPS } from "@/lib/steps";
import { useTheme } from "@/lib/theme";
import { cn } from "@/lib/utils";
import { STEP_COMPONENTS } from "@/steps";

/* ---------------------------------------------------------------
   Presentation shell. The step rail imitates a metro line: stations
   already passed are filled, the current one is a transfer ring.
   --------------------------------------------------------------- */

const INTERACTIVE_ROLES = new Set(["slider", "tab", "radio", "combobox", "listbox", "option", "menuitem", "spinbutton", "textbox"]);

function isTypingTarget(target: EventTarget | null) {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable) return true;
  const tag = target.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
  const role = target.getAttribute("role");
  return role !== null && INTERACTIVE_ROLES.has(role);
}

export function usePresentMode() {
  const [raw, setRaw] = useParam("present");
  const present = raw === "1";
  const set = useCallback(
    (on: boolean) => {
      setRaw(on ? "1" : null);
      try {
        if (on && !document.fullscreenElement) void document.documentElement.requestFullscreen?.().catch(() => undefined);
        if (!on && document.fullscreenElement) void document.exitFullscreen?.().catch(() => undefined);
      } catch {
        /* fullscreen is optional; large type still applies */
      }
    },
    [setRaw],
  );
  useEffect(() => {
    document.documentElement.classList.toggle("present", present);
    return () => document.documentElement.classList.remove("present");
  }, [present]);
  return [present, set] as const;
}

export function Deck() {
  const { n } = useRouteParams();
  const step = clampStep(n);
  const navigate = useNavigate();
  const { search } = useLocation();
  const [present, setPresent] = usePresentMode();
  const main = useRef<HTMLElement>(null);

  const go = useCallback(
    (target: number) => {
      if (target < 0 || target > LAST_STEP) return;
      navigate(`/step/${target}${search}`);
    },
    [navigate, search],
  );

  useEffect(() => {
    if (String(step) !== n) navigate(`/step/${step}${search}`, { replace: true });
  }, [step, n, navigate, search]);

  useEffect(() => {
    window.scrollTo({ top: 0 });
    document.title = `${step}. ${STEPS[step].short} · 서울 주거 의사결정 워크벤치`;
  }, [step]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || isTypingTarget(e.target)) return;
      if (e.key === "ArrowRight" || e.key === "PageDown") {
        e.preventDefault();
        go(step + 1);
      } else if (e.key === "ArrowLeft" || e.key === "PageUp") {
        e.preventDefault();
        go(step - 1);
      } else if (e.key === "Home") {
        go(0);
      } else if (e.key === "End") {
        go(LAST_STEP);
      } else if (e.key === "f" || e.key === "F") {
        setPresent(!present);
      } else if (e.key === "Escape" && present) {
        setPresent(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, step, present, setPresent]);

  const StepBody = STEP_COMPONENTS[step];

  return (
    <div className={cn("min-h-dvh", !present && "lg:grid lg:grid-cols-[17rem_minmax(0,1fr)]")}>
      <a href="#step-main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2">
        본문으로 건너뛰기
      </a>
      {!present && <SideRail current={step} />}
      <div className="min-w-0">
        {!present && <TopBar mode="deck" current={step} onPresent={() => setPresent(true)} />}
        <main
          id="step-main"
          ref={main}
          tabIndex={-1}
          className={cn(
            "mx-auto w-full px-4 outline-none sm:px-6 lg:px-10",
            present ? "max-w-[1240px] pb-28 pt-10 sm:pt-14" : "max-w-[1180px] pb-28 pt-6 sm:pt-10 lg:pb-16",
          )}
        >
          <div key={step} className="step-enter">
            <StepBody />
          </div>
          {!present && <Pager current={step} go={go} />}
        </main>
      </div>
      {present ? <PresentBar current={step} go={go} onExit={() => setPresent(false)} /> : <MobilePager current={step} go={go} />}
    </div>
  );
}

/* ---------------- brand + top bar ---------------- */

function BrandMark({ compact = false }: { compact?: boolean }) {
  return (
    <Link to="/step/0" className="group flex min-w-0 items-center gap-2.5 rounded-md">
      {/* a 구 × 월 ledger grid with one cell filled: the panel this project is built on */}
      <svg viewBox="0 0 32 32" className="size-8 shrink-0" aria-hidden>
        <rect x="1" y="1" width="30" height="30" rx="4" fill="var(--surface)" stroke="var(--ink)" strokeWidth="2" />
        <path d="M11.3 2v28M20.7 2v28M2 11.3h28M2 20.7h28" stroke="var(--line-strong)" strokeWidth="1.25" />
        <rect x="12" y="12" width="8" height="8" fill="var(--accent)" />
      </svg>
      <span className={cn("min-w-0 leading-tight", compact && "max-sm:hidden")}>
        <span className="block truncate font-serif text-[0.95rem] font-semibold text-ink">서울 주거 의사결정 워크벤치</span>
        <span className="block truncate text-2xs text-muted">데이터과학특론 4조 회고 분석</span>
      </span>
    </Link>
  );
}

export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  return (
    <Button variant="ghost" size="icon" onClick={toggle} aria-label={theme === "dark" ? "밝은 화면으로 바꾸기" : "어두운 화면으로 바꾸기"} title="화면 밝기 전환">
      {theme === "dark" ? <Sun aria-hidden /> : <Moon aria-hidden />}
    </Button>
  );
}

export type ShellMode = "deck" | "explore" | "glossary";

export function ModeSwitch({ mode }: { mode: ShellMode }) {
  const { search, pathname } = useLocation();
  const lastStep = useLastStep(pathname);
  const item = (active: boolean) =>
    cn(
      "flex h-9 items-center px-3 text-sm whitespace-nowrap first:border-r first:border-line-strong",
      active ? "bg-surface font-semibold text-ink shadow-[inset_0_-2px_0_var(--accent)]" : "bg-surface-2 text-ink-2 hover:text-ink",
    );
  return (
    <nav aria-label="화면 모드" className="flex overflow-hidden rounded-md border border-line-strong">
      <Link to={`/step/${lastStep}${stripPresent(search)}`} className={item(mode === "deck")} aria-current={mode === "deck" ? "page" : undefined}>
        발표 순서
      </Link>
      <Link to={`/explore/market${stripPresent(search)}`} className={item(mode === "explore")} aria-current={mode === "explore" ? "page" : undefined}>
        탐색 모드
      </Link>
    </nav>
  );
}

export function GlossaryLink({ active = false }: { active?: boolean }) {
  const { search } = useLocation();
  return (
    <Link
      to={`/glossary${stripPresent(search)}`}
      aria-current={active ? "page" : undefined}
      title="처음 보는 용어를 쉬운 말로 풀어 둔 사전"
      className={cn(
        "flex h-9 items-center gap-1.5 rounded-lg px-2.5 text-sm whitespace-nowrap",
        active ? "bg-accent-soft font-semibold text-accent" : "text-ink-2 hover:bg-surface-2 hover:text-ink",
      )}
    >
      <BookOpen className="size-4 shrink-0" aria-hidden />
      <span className="max-sm:sr-only">용어 사전</span>
    </Link>
  );
}

function stripPresent(search: string) {
  const p = new URLSearchParams(search);
  p.delete("present");
  const s = p.toString();
  return s ? `?${s}` : "";
}

let rememberedStep = 0;
function useLastStep(pathname: string) {
  const m = pathname.match(/^\/step\/(\d+)/);
  if (m) rememberedStep = clampStep(m[1]);
  return rememberedStep;
}

export function TopBar({ mode, current, onPresent }: { mode: ShellMode; current?: number; onPresent?: () => void }) {
  const { bundle } = useWorkbench();
  return (
    <header className="no-print sticky top-0 z-30 border-b border-line-strong bg-bg/90 backdrop-blur supports-[backdrop-filter]:bg-bg/80">
      <div className="mx-auto flex h-14 max-w-[1180px] items-center gap-3 px-4 sm:px-6 lg:px-10">
        <div className={cn("min-w-0", mode === "deck" && "lg:hidden")}>
          <BrandMark compact />
        </div>
        <dl className={cn("hidden min-w-0 gap-4 text-xs", mode === "deck" && "lg:flex")}>
          <div className="flex min-w-0 gap-1.5">
            <dt className="text-muted">{bundle.run.is_demo ? "자료" : "실행"}</dt>
            <dd className="truncate text-ink-2">{bundle.run.is_demo ? "합성 예시 자료" : bundle.run.run_id}</dd>
          </div>
          <div className="flex gap-1.5">
            <dt className="text-muted">자료 기준</dt>
            <dd className="tnum text-ink-2">{String(bundle.run.data_as_of ?? "").slice(0, 10)}</dd>
          </div>
        </dl>
        <div className="ml-auto flex items-center gap-1.5">
          <ModeSwitch mode={mode} />
          <GlossaryLink active={mode === "glossary"} />
          <ThemeToggle />
          {mode === "deck" && onPresent && (
            <Button variant="primary" size="sm" onClick={onPresent} className="max-sm:hidden" title="발표 모드 (F) · ←/→로 단계 이동, Esc로 종료">
              <Maximize2 aria-hidden />
              발표 모드
            </Button>
          )}
        </div>
      </div>
      {mode === "deck" && current !== undefined && <MobileStrip current={current} />}
    </header>
  );
}

/* ---------------- metro rail (desktop) ---------------- */

function SideRail({ current }: { current: number }) {
  const { search } = useLocation();
  const { bundle } = useWorkbench();
  return (
    <aside className="no-print sticky top-0 hidden h-dvh flex-col border-r border-line-strong bg-surface-2 lg:flex">
      <div className="border-b border-line-strong px-5 pb-4 pt-5">
        <BrandMark />
      </div>
      <nav aria-label="발표 단계" className="min-h-0 flex-1 overflow-y-auto">
        <p className="px-5 pb-2 pt-4 text-xs font-semibold text-muted">발표 순서</p>
        <ol className="border-y border-line">
          {STEPS.map((s) => {
            const state = s.n < current ? "past" : s.n === current ? "current" : "future";
            return (
              <li key={s.n} className="border-b border-line last:border-b-0">
                <Link
                  to={`/step/${s.n}${search}`}
                  aria-current={state === "current" ? "step" : undefined}
                  className={cn(
                    "relative grid min-h-11 grid-cols-[3rem_minmax(0,1fr)] items-stretch text-sm",
                    state === "current" ? "bg-surface text-ink" : "text-ink-2 hover:bg-surface/70 hover:text-ink",
                  )}
                >
                  {state === "current" && <span aria-hidden className="absolute inset-y-0 left-0 w-[3px] bg-accent" />}
                  <span
                    className={cn(
                      "tnum grid place-items-center border-r border-line font-serif text-base",
                      state === "current" ? "font-bold text-accent" : state === "past" ? "font-semibold text-ink-2" : "text-muted",
                    )}
                  >
                    {s.n}
                  </span>
                  <span className={cn("self-center px-3 py-2 leading-snug", state === "current" && "font-semibold")}>{s.short}</span>
                </Link>
              </li>
            );
          })}
        </ol>
      </nav>
      <div className="border-t border-line-strong px-5 py-4 text-2xs leading-relaxed text-muted">
        <p className="flex flex-wrap items-center gap-1">
          <kbd className="rounded-sm border border-line-strong bg-surface px-1">←</kbd>
          <kbd className="rounded-sm border border-line-strong bg-surface px-1">→</kbd>
          <span className="mr-2">단계 이동</span>
          <kbd className="rounded-sm border border-line-strong bg-surface px-1">F</kbd>
          <span>발표 모드</span>
        </p>
        <p className="mt-1">점선 밑줄 용어는 누르면 뜻이 나옵니다.</p>
        <p className="mt-1">{bundle.run.notice}</p>
      </div>
    </aside>
  );
}

/* ---------------- mobile station strip ---------------- */

function MobileStrip({ current }: { current: number }) {
  const { search } = useLocation();
  return (
    <nav aria-label="발표 단계" className="border-t border-line px-4 py-2 sm:px-6 lg:hidden">
      <ol style={{ gridTemplateColumns: `repeat(${STEPS.length}, minmax(0, 1fr))` }} className="grid overflow-hidden rounded-md border border-line-strong bg-surface">
        {STEPS.map((s) => {
          const active = s.n === current;
          return (
            <li key={s.n} className="border-r border-line last:border-r-0">
              <Link
                to={`/step/${s.n}${search}`}
                aria-label={`${s.n}단계 ${s.short}`}
                aria-current={active ? "step" : undefined}
                className={cn(
                  "tnum grid h-8 place-items-center font-serif text-sm",
                  active ? "bg-accent font-bold text-accent-ink" : s.n < current ? "bg-surface-2 font-semibold text-ink-2" : "text-muted",
                )}
              >
                {s.n}
              </Link>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

/* ---------------- pagers ---------------- */

function Pager({ current, go }: { current: number; go: (n: number) => void }) {
  const prev = STEPS[current - 1];
  const next = STEPS[current + 1];
  return (
    <nav aria-label="이전·다음 단계" className="no-print mt-14 hidden grid-cols-2 gap-3 border-t border-line pt-6 lg:grid">
      <div>
        {prev && (
          <button type="button" onClick={() => go(prev.n)} className="group flex w-full cursor-pointer flex-col items-start rounded-md border border-line-strong bg-surface/60 px-4 py-3 text-left hover:border-ink-2 hover:bg-surface">
            <span className="flex items-center gap-1 text-xs text-muted">
              <ChevronLeft className="size-3.5" aria-hidden /> 이전 단계
            </span>
            <span className="mt-0.5 font-serif text-lg font-semibold text-ink">
              {prev.n}. {prev.short}
            </span>
          </button>
        )}
      </div>
      <div>
        {next && (
          <button type="button" onClick={() => go(next.n)} className="group flex w-full cursor-pointer flex-col items-end rounded-md border border-line-strong bg-surface/60 px-4 py-3 text-right hover:border-accent hover:bg-surface">
            <span className="flex items-center gap-1 text-xs text-muted">
              다음 단계 <ChevronRight className="size-3.5" aria-hidden />
            </span>
            <span className="mt-0.5 font-serif text-lg font-semibold text-ink">
              {next.n}. {next.short}
            </span>
          </button>
        )}
      </div>
    </nav>
  );
}

function MobilePager({ current, go }: { current: number; go: (n: number) => void }) {
  return (
    <nav aria-label="이전·다음 단계" className="no-print fixed inset-x-0 bottom-0 z-30 border-t border-line-strong bg-bg lg:hidden">
      <div className="mx-auto flex h-14 max-w-[1180px] items-center justify-between gap-2 px-4">
        <Button variant="ghost" size="sm" onClick={() => go(current - 1)} disabled={current === 0} aria-label="이전 단계">
          <ChevronLeft aria-hidden /> 이전
        </Button>
        <p className="min-w-0 truncate text-sm font-semibold text-ink">
          <span className="tnum text-accent">{current}</span> {STEPS[current].short}
        </p>
        <Button variant="ghost" size="sm" onClick={() => go(current + 1)} disabled={current === LAST_STEP} aria-label="다음 단계">
          다음 <ChevronRight aria-hidden />
        </Button>
      </div>
    </nav>
  );
}

function PresentBar({ current, go, onExit }: { current: number; go: (n: number) => void; onExit: () => void }) {
  return (
    <nav
      aria-label="발표 진행"
      className="no-print fixed inset-x-0 bottom-0 z-30 border-t border-line-strong bg-bg"
    >
      <div className="mx-auto flex h-14 max-w-[1240px] items-center gap-3 px-4 sm:px-6 lg:px-10">
        <ol style={{ gridTemplateColumns: `repeat(${STEPS.length}, minmax(0, 1fr))` }} className="hidden flex-1 overflow-hidden rounded-md border border-line-strong sm:grid" aria-label="단계 진행">
          {STEPS.map((s) => (
            <li key={s.n} className="border-r border-line last:border-r-0">
              <button
                type="button"
                onClick={() => go(s.n)}
                aria-label={`${s.n}단계 ${s.short}`}
                aria-current={s.n === current ? "step" : undefined}
                className={cn(
                  "tnum block h-8 w-full cursor-pointer font-serif text-sm",
                  s.n === current ? "bg-accent font-bold text-accent-ink" : s.n < current ? "bg-surface-2 text-ink-2 hover:text-ink" : "bg-surface text-muted hover:text-ink",
                )}
              >
                {s.n}
              </button>
            </li>
          ))}
        </ol>
        <p className="min-w-0 flex-1 truncate text-sm text-ink-2 sm:max-w-[16rem] sm:flex-none sm:text-right">
          <span className="tnum font-semibold text-accent">{current}</span> <span className="text-muted">/ {LAST_STEP}</span> {STEPS[current].short}
        </p>
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="icon" onClick={() => go(current - 1)} disabled={current === 0} aria-label="이전 단계">
            <ChevronLeft aria-hidden />
          </Button>
          <Button variant="ghost" size="icon" onClick={() => go(current + 1)} disabled={current === LAST_STEP} aria-label="다음 단계">
            <ChevronRight aria-hidden />
          </Button>
          <ThemeToggle />
          <Button variant="outline" size="sm" onClick={onExit} title="발표 모드 끝내기 (Esc)">
            <Minimize2 aria-hidden />
            <span className="max-sm:sr-only">끝내기</span>
          </Button>
        </div>
      </div>
    </nav>
  );
}

/* ---------------- step frame ---------------- */

export function StepHeader({ n, children, aside }: { n: number; children?: ReactNode; /** replaces the verdict seal column (step 0 stamps its seal on the map) */ aside?: ReactNode }) {
  const meta = STEPS[n];
  return (
    <header className="mb-8 sm:mb-10">
      <div className={cn("grid items-start gap-x-10 gap-y-6", aside ? "lg:grid-cols-[minmax(0,1fr)_minmax(0,0.95fr)]" : "lg:grid-cols-[minmax(0,1fr)_auto]")}>
        <div className="min-w-0">
          <dl className="inline-flex max-w-full flex-wrap overflow-hidden rounded-md border border-line-strong bg-surface text-xs">
            <div className="flex">
              <dt className="border-r border-line bg-surface-2 px-2.5 py-1.5 text-muted">단계</dt>
              <dd className="tnum px-2.5 py-1.5 font-semibold text-ink">
                {n} <span className="font-normal text-muted">/ {LAST_STEP}</span>
              </dd>
            </div>
            {meta.ref && (
              <div className="flex border-l border-line">
                <dt className="border-r border-line bg-surface-2 px-2.5 py-1.5 text-muted">근거</dt>
                <dd className="px-2.5 py-1.5 text-ink-2">{meta.ref}</dd>
              </div>
            )}
          </dl>
          <h1 className="mt-5 max-w-[20ch] text-3xl leading-[1.18] font-semibold tracking-[-0.025em] text-ink text-balance sm:text-4xl">{meta.title}</h1>
          <div className="mt-6 flex max-w-[64ch] overflow-hidden rounded-md border border-line-strong bg-surface">
            <p className="flex shrink-0 items-start border-r border-line bg-surface-2 px-3 py-3 text-xs font-semibold text-accent sm:px-4">이 단계의 질문</p>
            <p className="min-w-0 px-4 py-3 text-base font-medium leading-snug text-ink sm:text-lg">{meta.question}</p>
          </div>
          {children}
        </div>
        {aside ?? <StepVerdictMark n={n} className="lg:mt-2 lg:w-[15rem] lg:flex-col lg:items-start" />}
      </div>
      <EasySummaryBox n={n} />
    </header>
  );
}
