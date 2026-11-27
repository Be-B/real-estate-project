import { ChevronLeft, ChevronRight, Maximize2, Minimize2, Moon, Sun } from "lucide-react";
import { useCallback, useEffect, useRef, type ReactNode } from "react";
import { Link, useLocation, useNavigate, useParams as useRouteParams } from "react-router";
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
      <svg viewBox="0 0 32 32" className="size-8 shrink-0" aria-hidden>
        <rect width="32" height="32" rx="8" className="fill-accent" />
        <path d="M8 22V12m8 10V8m8 14v-7" stroke="var(--accent-ink)" strokeWidth="3" strokeLinecap="round" />
        <circle cx="8" cy="12" r="2.6" fill="var(--accent-ink)" />
        <circle cx="16" cy="8" r="2.6" fill="var(--accent-ink)" />
        <circle cx="24" cy="15" r="2.6" fill="var(--accent-ink)" />
      </svg>
      <span className={cn("min-w-0 leading-tight", compact && "max-sm:hidden")}>
        <span className="block truncate text-sm font-semibold text-ink">서울 주거 의사결정 워크벤치</span>
        <span className="block truncate text-2xs text-muted">데이터과학특론 4조 · 회고 분석</span>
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

export function ModeSwitch({ mode }: { mode: "deck" | "explore" }) {
  const { search, pathname } = useLocation();
  const lastStep = useLastStep(pathname);
  const item = (active: boolean) =>
    cn(
      "flex h-9 items-center rounded-md px-3 text-sm whitespace-nowrap",
      active ? "bg-surface font-semibold text-ink shadow-[0_1px_2px_rgb(0_0_0/0.12)]" : "text-ink-2 hover:text-ink",
    );
  return (
    <nav aria-label="화면 모드" className="flex rounded-lg border border-line-strong bg-surface-2 p-0.5">
      <Link to={`/step/${lastStep}${stripPresent(search)}`} className={item(mode === "deck")} aria-current={mode === "deck" ? "page" : undefined}>
        발표 순서
      </Link>
      <Link to={`/explore/market${stripPresent(search)}`} className={item(mode === "explore")} aria-current={mode === "explore" ? "page" : undefined}>
        탐색 모드
      </Link>
    </nav>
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

export function TopBar({ mode, current, onPresent }: { mode: "deck" | "explore"; current?: number; onPresent?: () => void }) {
  const { bundle } = useWorkbench();
  return (
    <header className="no-print sticky top-0 z-30 border-b border-line bg-bg/90 backdrop-blur supports-[backdrop-filter]:bg-bg/75">
      <div className="mx-auto flex h-14 max-w-[1180px] items-center gap-3 px-4 sm:px-6 lg:px-10">
        <div className={cn("min-w-0", mode === "deck" && "lg:hidden")}>
          <BrandMark compact />
        </div>
        <div className={cn("hidden min-w-0 text-xs text-muted", mode === "deck" && "lg:block")}>
          {bundle.run.is_demo ? "합성 예시 자료" : `실행 ${bundle.run.run_id}`} · 자료 기준 {String(bundle.run.data_as_of ?? "").slice(0, 10)}
        </div>
        <div className="ml-auto flex items-center gap-1.5">
          <ModeSwitch mode={mode} />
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
    <aside className="no-print sticky top-0 hidden h-dvh flex-col border-r border-line bg-surface lg:flex">
      <div className="px-5 pb-4 pt-5">
        <BrandMark />
      </div>
      <nav aria-label="발표 단계" className="min-h-0 flex-1 overflow-y-auto px-3 pb-4">
        <ol>
          {STEPS.map((s) => {
            const state = s.n < current ? "past" : s.n === current ? "current" : "future";
            const last = s.n === LAST_STEP;
            return (
              <li key={s.n} className="relative">
                {!last && (
                  <span
                    aria-hidden
                    className={cn("absolute left-[1.3rem] top-[1.55rem] h-[calc(100%-0.6rem)] w-[3px] -translate-x-1/2 rounded-full", s.n < current ? "bg-accent" : "bg-line-strong")}
                  />
                )}
                <Link
                  to={`/step/${s.n}${search}`}
                  aria-current={state === "current" ? "step" : undefined}
                  className={cn(
                    "relative flex min-h-11 items-start gap-3 rounded-lg py-2 pl-3 pr-2 text-sm",
                    state === "current" ? "bg-accent-soft text-ink" : "text-ink-2 hover:bg-surface-2 hover:text-ink",
                  )}
                >
                  <Station state={state} />
                  <span className="min-w-0 pt-px">
                    <span className={cn("tnum mr-1.5", state === "current" ? "font-semibold text-accent" : "text-muted")}>{s.n}</span>
                    <span className={cn(state === "current" && "font-semibold")}>{s.short}</span>
                  </span>
                </Link>
              </li>
            );
          })}
        </ol>
      </nav>
      <div className="border-t border-line px-5 py-4 text-2xs leading-relaxed text-muted">
        <p>
          <kbd className="rounded border border-line-strong px-1">←</kbd> <kbd className="rounded border border-line-strong px-1">→</kbd> 단계 이동 ·{" "}
          <kbd className="rounded border border-line-strong px-1">F</kbd> 발표 모드
        </p>
        <p className="mt-1">{bundle.run.notice}</p>
      </div>
    </aside>
  );
}

function Station({ state, size = "md" }: { state: "past" | "current" | "future"; size?: "sm" | "md" }) {
  const dims = size === "sm" ? "size-3" : "size-4";
  return (
    <span aria-hidden className={cn("relative z-[1] mt-[0.2rem] grid shrink-0 place-items-center rounded-full", size === "sm" ? "size-3.5" : "size-[1.15rem]")}>
      <span
        className={cn(
          "block rounded-full border-[3px]",
          dims,
          state === "past" && "border-accent bg-accent",
          state === "current" && "size-[1.15rem] border-accent bg-surface ring-2 ring-accent/25",
          state === "future" && "border-line-strong bg-surface",
        )}
      />
    </span>
  );
}

/* ---------------- mobile station strip ---------------- */

function MobileStrip({ current }: { current: number }) {
  const { search } = useLocation();
  return (
    <nav aria-label="발표 단계" className="border-t border-line px-4 py-2 sm:px-6 lg:hidden">
      <ol className="relative flex items-center justify-between">
        <span aria-hidden className="absolute inset-x-3 top-1/2 h-[3px] -translate-y-1/2 rounded-full bg-line-strong" />
        <span
          aria-hidden
          className="absolute left-3 top-1/2 h-[3px] -translate-y-1/2 rounded-full bg-accent"
          style={{ width: `calc((100% - 1.5rem) * ${current / LAST_STEP})` }}
        />
        {STEPS.map((s) => {
          const active = s.n === current;
          return (
            <li key={s.n} className="relative">
              <Link
                to={`/step/${s.n}${search}`}
                aria-label={`${s.n}단계 ${s.short}`}
                aria-current={active ? "step" : undefined}
                className={cn(
                  "tnum grid size-7 place-items-center rounded-full border-[2.5px] text-[0.7rem] font-semibold",
                  s.n < current && "border-accent bg-accent text-accent-ink",
                  active && "size-8 border-accent bg-surface text-accent",
                  s.n > current && "border-line-strong bg-surface text-muted",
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
          <button type="button" onClick={() => go(prev.n)} className="group flex w-full cursor-pointer flex-col items-start rounded-xl border border-line px-4 py-3 text-left hover:border-line-strong hover:bg-surface">
            <span className="flex items-center gap-1 text-xs text-muted">
              <ChevronLeft className="size-3.5" aria-hidden /> 이전 단계
            </span>
            <span className="mt-0.5 font-semibold text-ink">
              {prev.n}. {prev.short}
            </span>
          </button>
        )}
      </div>
      <div>
        {next && (
          <button type="button" onClick={() => go(next.n)} className="group flex w-full cursor-pointer flex-col items-end rounded-xl border border-line px-4 py-3 text-right hover:border-accent hover:bg-surface">
            <span className="flex items-center gap-1 text-xs text-muted">
              다음 단계 <ChevronRight className="size-3.5" aria-hidden />
            </span>
            <span className="mt-0.5 font-semibold text-ink">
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
    <nav aria-label="이전·다음 단계" className="no-print fixed inset-x-0 bottom-0 z-30 border-t border-line bg-bg/95 backdrop-blur lg:hidden">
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
      className="no-print fixed inset-x-0 bottom-0 z-30 border-t border-line bg-bg/90 opacity-80 backdrop-blur transition-opacity hover:opacity-100 focus-within:opacity-100"
    >
      <div className="mx-auto flex h-14 max-w-[1240px] items-center gap-3 px-4 sm:px-6 lg:px-10">
        <ol className="relative hidden flex-1 items-center justify-between sm:flex" aria-label="단계 진행">
          <span aria-hidden className="absolute inset-x-1 top-1/2 h-[3px] -translate-y-1/2 rounded-full bg-line-strong" />
          <span aria-hidden className="absolute left-1 top-1/2 h-[3px] -translate-y-1/2 rounded-full bg-accent" style={{ width: `calc((100% - 0.5rem) * ${current / LAST_STEP})` }} />
          {STEPS.map((s) => (
            <li key={s.n} className="relative">
              <button
                type="button"
                onClick={() => go(s.n)}
                aria-label={`${s.n}단계 ${s.short}`}
                aria-current={s.n === current ? "step" : undefined}
                className={cn(
                  "block cursor-pointer rounded-full border-[2.5px]",
                  s.n === current ? "size-4 border-accent bg-surface" : s.n < current ? "size-3 border-accent bg-accent" : "size-3 border-line-strong bg-surface",
                )}
              />
            </li>
          ))}
        </ol>
        <p className="min-w-0 flex-1 truncate text-sm text-ink-2 sm:max-w-[16rem] sm:flex-none sm:text-right">
          <span className="tnum font-semibold text-accent">{current}</span> / {LAST_STEP} · {STEPS[current].short}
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

export function StepHeader({ n, children }: { n: number; children?: ReactNode }) {
  const meta = STEPS[n];
  return (
    <header className="mb-8 sm:mb-10">
      <p className="flex items-center gap-2 text-sm text-ink-2">
        <span className="tnum grid size-7 place-items-center rounded-full border-[2.5px] border-accent text-xs font-bold text-accent" aria-hidden>
          {n}
        </span>
        <span>
          {n}단계 <span className="text-muted">/ {LAST_STEP}</span>
          {meta.ref && <span className="text-muted"> · {meta.ref}</span>}
        </span>
      </p>
      <h1 className="mt-4 max-w-[22ch] text-3xl font-bold tracking-[-0.03em] text-ink text-balance sm:text-4xl">{meta.title}</h1>
      <div className="mt-6 max-w-[62ch] border-l-[3px] border-accent pl-4">
        <p className="text-xs font-medium text-accent">이 단계의 질문</p>
        <p className="mt-1 text-lg font-medium leading-snug text-ink sm:text-xl">{meta.question}</p>
      </div>
      {children}
    </header>
  );
}
