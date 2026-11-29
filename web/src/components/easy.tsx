import * as Collapsible from "@radix-ui/react-collapsible";
import * as Tooltip from "@radix-ui/react-tooltip";
import { ChevronRight, Eye, HelpCircle, Lightbulb } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import { EASY_SUMMARIES, WHY_ITEMS, type WhyItem } from "@/lib/easy";
import { GLOSSARY, type GlossaryEntry, type TermId } from "@/lib/glossary";
import { cn } from "@/lib/utils";

/* ---------------------------------------------------------------
   Beginner layer, styled as a civil-service form: ruled rows with
   shaded label cells. Always on, in the deck and in presentation mode.
   --------------------------------------------------------------- */

export function TermProvider({ children }: { children: ReactNode }) {
  return (
    <Tooltip.Provider delayDuration={120} skipDelayDuration={300}>
      {children}
    </Tooltip.Provider>
  );
}

/**
 * Underlined glossary term. Hover or focus shows the definition; click, tap or
 * Enter toggles it (Radix Tooltip alone never opens on touch); Esc or an outside
 * tap closes it. The trigger is a real button, so it is in the tab order.
 */
export function Term({ id, children, className }: { id: TermId; children?: ReactNode; className?: string }) {
  const entry: GlossaryEntry = GLOSSARY[id];
  const [open, setOpen] = useState(false);
  // Radix closes the tooltip on the trigger's own pointerdown; remember the state from before that.
  const before = useRef<boolean | null>(null);
  return (
    <Tooltip.Root open={open} onOpenChange={setOpen}>
      <Tooltip.Trigger asChild>
        <button
          type="button"
          data-term={id}
          className={cn(
            "inline cursor-help rounded-[3px] text-left underline decoration-accent decoration-dotted decoration-[1.5px] underline-offset-[0.22em] transition-colors hover:bg-accent-soft data-[state=delayed-open]:bg-accent-soft data-[state=instant-open]:bg-accent-soft",
            className,
          )}
          onPointerDown={() => {
            before.current = open;
          }}
          onClick={(e) => {
            e.preventDefault();
            const was = before.current ?? open;
            before.current = null;
            setOpen(!was);
          }}
        >
          {children ?? entry.term}
        </button>
      </Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content
          side="top"
          align="center"
          sideOffset={6}
          collisionPadding={12}
          className="term-pop z-50 w-max max-w-[min(21rem,calc(100vw-1.5rem))] rounded-md border border-line-strong bg-surface px-3.5 py-3 text-left text-sm leading-relaxed text-ink shadow-[var(--shadow-pop)]"
        >
          <p className="flex flex-wrap items-baseline gap-x-1.5 font-serif font-semibold">
            <span>{entry.term}</span>
            {entry.aka && <span className="text-2xs font-normal text-muted">{entry.aka}</span>}
          </p>
          <p className="mt-1 text-ink-2">{entry.short}</p>
          <p className="mt-2 border-t border-line pt-1.5 text-2xs text-muted">전체 설명과 예시는 상단 ‘용어 사전’에</p>
          <Tooltip.Arrow width={12} height={6} className="fill-[var(--line-strong)]" />
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}

/* ---------- "이 그래프 읽는 법" ---------- */
export function ReadingGuide({ items, className, title = "이 그래프 읽는 법" }: { items: ReactNode[]; className?: string; title?: string }) {
  return (
    <div role="note" aria-label={title} className={cn("reading-guide flex gap-2.5 rounded-md border border-dashed border-line-strong bg-bg px-3.5 py-2.5", className)}>
      <Eye className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
      <div className="min-w-0">
        <p className="text-xs font-semibold text-ink">{title}</p>
        <ul className="mt-1 space-y-1 text-[0.8125rem] leading-relaxed text-ink-2">
          {items.map((item, i) => (
            <li key={i} className="flex gap-1.5">
              <span className="mt-[0.68em] block h-px w-2 shrink-0 bg-accent" aria-hidden />
              <span className="min-w-0">{item}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

/* ---------- "왜 이렇게 했나요?" (closed by default so slides stay clean) ---------- */
export function WhyBox({ items, className }: { items: WhyItem[]; className?: string }) {
  if (!items.length) return null;
  return (
    <Collapsible.Root className={cn("group/why", className)}>
      <Collapsible.Trigger className="flex min-h-11 w-full cursor-pointer items-center gap-2 rounded-lg py-2 text-left text-sm font-semibold text-ink hover:text-accent">
        <HelpCircle className="size-4 shrink-0 text-accent" aria-hidden />
        <span>왜 이렇게 했나요?</span>
        <span className="tnum rounded-sm border border-line-strong px-1.5 py-px text-2xs font-medium text-muted">방법 질문 {items.length}개</span>
        <ChevronRight className="ml-auto size-4 shrink-0 text-muted transition-transform group-data-[state=open]/why:rotate-90" aria-hidden />
      </Collapsible.Trigger>
      <Collapsible.Content>
        <dl className="grid gap-x-8 gap-y-4 pb-4 pt-1 md:grid-cols-2">
          {items.map((item) => (
            <div key={item.q} className="min-w-0 border-l-2 border-accent/50 py-1 pl-4">
              <dt className="font-serif text-[0.95rem] font-semibold leading-snug text-ink">{item.q}</dt>
              <dd className="mt-1.5 text-sm leading-relaxed text-ink-2">{item.a}</dd>
            </div>
          ))}
        </dl>
      </Collapsible.Content>
    </Collapsible.Root>
  );
}

/* ---------- "한 줄 요약 · 쉽게 말하면": a ruled form, label cells on the left ---------- */
export function EasySummaryBox({ n }: { n: number }) {
  const s = EASY_SUMMARIES[n];
  if (!s) return null;
  const why = WHY_ITEMS[n] ?? [];
  const rows: [string, string][] = [
    ["질문", s.question],
    ["한 일", s.did],
    ["알게 된 것", s.found],
  ];
  return (
    <section aria-labelledby={`easy-${n}`} className="easy-box mt-8 overflow-hidden rounded-2xl border border-line-strong bg-surface">
      <h2 id={`easy-${n}`} className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5 border-b border-line-strong px-4 py-3 sm:px-5">
        <span className="text-lg font-semibold text-ink">쉽게 말하면</span>
        <span className="font-sans text-xs font-normal tracking-normal text-muted">처음 보는 분을 위한 한 줄 요약</span>
      </h2>
      <div className={cn("grid", s.analogy && "lg:grid-cols-[minmax(0,1fr)_minmax(0,18rem)]")}>
        <dl className="grid sm:grid-cols-[6.5rem_minmax(0,1fr)]">
          {rows.map(([k, v], i) => (
            <div key={k} className={cn("contents", i > 0 && "[&>*]:border-t [&>*]:border-line")}>
              <dt className="bg-surface-2 px-4 pb-0.5 pt-2.5 text-xs font-semibold text-accent sm:border-r sm:border-line sm:px-4 sm:py-3">{k}</dt>
              <dd className={cn("min-w-0 px-4 pb-3 pt-1.5 text-[0.95rem] leading-relaxed max-sm:border-t-0! sm:px-5 sm:py-3", k === "알게 된 것" ? "font-semibold text-ink" : "text-ink-2")}>{v}</dd>
            </div>
          ))}
        </dl>
        {s.analogy && (
          <p className="flex gap-2.5 border-t border-line bg-accent-soft/60 px-4 py-3.5 text-sm leading-relaxed text-ink lg:border-l lg:border-t-0 lg:px-5">
            <Lightbulb className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
            <span>
              <span className="mb-0.5 block text-xs font-semibold text-accent">일상으로 비유하면</span>
              {s.analogy}
            </span>
          </p>
        )}
      </div>
      <WhyBox items={why} className="border-t border-line-strong px-4 sm:px-5" />
    </section>
  );
}
