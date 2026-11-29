import { Lightbulb, Search, X } from "lucide-react";
import { useEffect, useMemo } from "react";
import { Link, useLocation } from "react-router";
import { TopBar } from "@/components/Shell";
import { GLOSSARY, GLOSSARY_GROUPS, searchGlossary, type GlossaryEntry, type GlossaryGroup, type TermId } from "@/lib/glossary";
import { useParams } from "@/lib/state";
import { STEPS } from "@/lib/steps";
import { cn } from "@/lib/utils";

/** #/glossary — every term with a plain definition, an everyday example, and the steps that use it. */
export function GlossaryPage() {
  const [params, patch] = useParams();
  const { search } = useLocation();
  const query = params.get("q") ?? "";
  const rawGroup = params.get("g");
  const group = GLOSSARY_GROUPS.find((g) => g === rawGroup) ?? null;
  const focus = params.get("t");

  const ids = useMemo(() => {
    const hits = searchGlossary(query);
    return group ? hits.filter((id) => GLOSSARY[id].group === group) : hits;
  }, [query, group]);
  const byGroup = GLOSSARY_GROUPS.map((g) => ({ group: g, ids: ids.filter((id) => GLOSSARY[id].group === g) })).filter((x) => x.ids.length);
  const total = Object.keys(GLOSSARY).length;

  useEffect(() => {
    document.title = "용어 사전 · 서울 주거 의사결정 워크벤치";
    window.scrollTo({ top: 0 });
  }, []);

  useEffect(() => {
    if (!focus) return;
    const el = document.getElementById(`term-${focus}`);
    el?.scrollIntoView({ block: "center" });
  }, [focus]);

  const stepSearch = useMemo(() => {
    const p = new URLSearchParams(search);
    ["q", "g", "t", "present"].forEach((k) => p.delete(k));
    const s = p.toString();
    return s ? `?${s}` : "";
  }, [search]);

  return (
    <div className="min-h-dvh">
      <a href="#glossary-main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2">
        본문으로 건너뛰기
      </a>
      <TopBar mode="glossary" />
      <main id="glossary-main" tabIndex={-1} className="mx-auto w-full max-w-[1180px] px-4 pb-24 pt-8 outline-none sm:px-6 sm:pt-12 lg:px-10">
        <header className="max-w-[68ch]">
          <p className="flex items-center gap-2 text-sm text-ink-2">
            <span className="rounded-sm border border-line-strong bg-surface-2 px-2 py-1 text-xs font-semibold text-ink-2">용어 사전</span>
            <span className="tnum text-muted">{total}개 용어</span>
          </p>
          <h1 className="mt-4 text-3xl font-bold tracking-[-0.03em] text-ink text-balance sm:text-4xl">처음 보는 말을 쉬운 말로</h1>
          <p className="mt-4 text-base text-ink-2">
            발표 화면에서 점선 밑줄이 그어진 말은 마우스를 올리거나 누르면 짧은 뜻이 나옵니다. 여기에는 그 뜻과 일상 예시, 그 말이 나오는 단계를 함께 모았습니다. 단계 번호를 누르면 그 화면으로 갑니다.
          </p>
        </header>

        <div className="sticky top-14 z-20 -mx-4 mt-8 border-b border-line bg-bg/95 px-4 py-3 backdrop-blur sm:-mx-6 sm:px-6 lg:-mx-10 lg:px-10">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
            <label className="relative block min-w-0 lg:w-80">
              <span className="sr-only">용어 찾기</span>
              <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
              <input
                type="search"
                value={query}
                onChange={(e) => patch({ q: e.target.value, t: null })}
                placeholder="예: 신뢰구간, MAE, 전세가율"
                className="h-11 w-full rounded-lg border border-line-strong bg-surface pl-9 pr-9 text-base text-ink outline-none placeholder:text-muted focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring"
              />
              {query && (
                <button type="button" onClick={() => patch({ q: null })} aria-label="검색어 지우기" className="absolute right-1.5 top-1/2 grid size-8 -translate-y-1/2 cursor-pointer place-items-center rounded-md text-muted hover:text-ink">
                  <X className="size-4" aria-hidden />
                </button>
              )}
            </label>
            <div role="group" aria-label="분류로 거르기" className="scrollbar-none -mx-1 flex gap-1.5 overflow-x-auto px-1 pb-0.5">
              <GroupChip label="전체" active={!group} onClick={() => patch({ g: null })} />
              {GLOSSARY_GROUPS.map((g) => (
                <GroupChip key={g} label={g} active={group === g} onClick={() => patch({ g: group === g ? null : g })} />
              ))}
            </div>
          </div>
        </div>

        <p className="mt-4 text-sm text-muted" aria-live="polite">
          {ids.length === total ? `모든 용어 ${total}개` : `${ids.length}개 용어가 맞습니다`}
        </p>

        {byGroup.length === 0 ? (
          <p className="mt-10 rounded-2xl border border-dashed border-line-strong bg-surface px-5 py-8 text-center text-ink-2">맞는 용어가 없습니다. 다른 말로 찾아보세요.</p>
        ) : (
          byGroup.map(({ group: g, ids: list }) => (
            <section key={g} className="mt-8" aria-labelledby={`group-${g}`}>
              <h2 id={`group-${g}`} className="flex items-baseline gap-2 border-b border-line pb-2 text-xl font-semibold tracking-[-0.015em] text-ink">
                {g} <span className="tnum text-sm font-normal text-muted">{list.length}</span>
              </h2>
              <ul className="mt-4 grid gap-4 md:grid-cols-2">
                {list.map((id) => (
                  <TermCard key={id} id={id} entry={GLOSSARY[id]} focused={focus === id} stepSearch={stepSearch} />
                ))}
              </ul>
            </section>
          ))
        )}

        <p className="mt-12 text-xs text-muted">정의는 프로젝트 문서의 Q&amp;A 준비 용어집(docs/qa-prep.md)을 쉬운 말로 옮긴 것입니다. 실제 수치는 각 단계 화면에 있습니다.</p>
      </main>
    </div>
  );
}

function GroupChip({ label, active, onClick }: { label: GlossaryGroup | "전체"; active: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn(
        "h-9 shrink-0 cursor-pointer rounded-md border px-3.5 text-sm whitespace-nowrap transition-colors",
        active ? "border-accent bg-accent text-accent-ink font-semibold" : "border-line-strong bg-surface text-ink-2 hover:border-accent hover:text-ink",
      )}
    >
      {label}
    </button>
  );
}

function TermCard({ id, entry, focused, stepSearch }: { id: TermId; entry: GlossaryEntry; focused: boolean; stepSearch: string }) {
  return (
    <li id={`term-${id}`} className={cn("flex min-w-0 flex-col rounded-2xl border bg-surface p-5", focused ? "border-accent ring-2 ring-accent/25" : "border-line-strong")}>
      <h3 className="text-lg font-semibold tracking-[-0.01em] text-ink">
        {entry.term}
        {entry.aka && <span className="ml-2 text-sm font-normal text-muted">{entry.aka}</span>}
      </h3>
      <p className="mt-2 text-[0.95rem] leading-relaxed text-ink-2">{entry.short}</p>
      <p className="mt-3 flex gap-2.5 rounded-xl bg-accent-soft px-3.5 py-2.5 text-sm leading-relaxed text-ink">
        <Lightbulb className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
        <span>
          <span className="mb-0.5 block text-2xs font-semibold text-accent">일상 예시</span>
          {entry.example}
        </span>
      </p>
      <div className="mt-auto pt-4">
        <p className="text-2xs font-medium text-muted">쓰이는 단계</p>
        <ul className="mt-1.5 flex flex-wrap gap-1.5">
          {entry.steps.map((n) => (
            <li key={n}>
              <Link
                to={`/step/${n}${stepSearch}`}
                className="inline-flex h-8 items-center gap-1.5 rounded-md border border-line-strong px-2.5 text-xs text-ink-2 hover:border-accent hover:text-ink"
              >
                <span className="tnum grid size-5 place-items-center rounded-sm border border-accent font-serif text-[0.7rem] font-bold text-accent">{n}</span>
                {STEPS[n].short}
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </li>
  );
}
