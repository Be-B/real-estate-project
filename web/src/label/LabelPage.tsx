import { ChevronLeft, ChevronRight, RotateCw, SkipForward } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { ThemeToggle } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { Disclosure } from "@/components/ui/disclosure";
import { displayText, fetchSession, LabelApiError, labelForKey, nextUnlabeled, saveLabel, tokenFromHash, type LabelSession } from "@/lib/labeling";
import { cn } from "@/lib/utils";

/* ---------------------------------------------------------------
   Blind human labeling (#/label?t=TOKEN). Outside the presentation
   sequence. Items arrive only from the token-gated local API; model
   labels are never sent to this page.
   --------------------------------------------------------------- */

const COPY = {
  news: {
    title: "뉴스 제목 라벨링",
    question: "이 제목은 서울 주택가격이 어느 쪽으로 움직인다고 말하나요?",
    note: "제목만 보고 판단합니다. 기사 본문은 찾아보지 않습니다.",
  },
  youtube: {
    title: "YouTube 댓글 라벨링",
    question: "이 댓글을 쓴 사람의 전반적인 감정은 어느 쪽인가요?",
    note: "댓글 문장만 보고 판단합니다. 영상이나 작성자는 찾아보지 않습니다.",
  },
} as const;

type Pending = { label: string; state: "saving" | "error"; message?: string };
type Load = { kind: "loading" } | { kind: "error"; status: number; message: string } | { kind: "ready"; session: LabelSession };

function useHashToken() {
  const [token, setToken] = useState(() => tokenFromHash(window.location.hash));
  useEffect(() => {
    const onChange = () => setToken(tokenFromHash(window.location.hash));
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return token;
}

export function LabelPage() {
  const token = useHashToken();
  const [load, setLoad] = useState<Load>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    document.title = "라벨링 · 서울 주거 의사결정 워크벤치";
  }, []);

  useEffect(() => {
    if (!token) return;
    let alive = true;
    setLoad({ kind: "loading" });
    fetchSession(token)
      .then((session) => alive && setLoad({ kind: "ready", session }))
      .catch((e: unknown) => {
        if (!alive) return;
        const status = e instanceof LabelApiError ? e.status : 0;
        setLoad({ kind: "error", status, message: e instanceof Error ? e.message : String(e) });
      });
    return () => {
      alive = false;
    };
  }, [token, attempt]);

  let body;
  if (!token || (load.kind === "error" && load.status === 401)) {
    body = <NoAccess invalid={Boolean(token)} />;
  } else if (load.kind === "loading") {
    body = (
      <p className="py-16 text-center text-sm text-muted" aria-busy="true">
        라벨링 항목을 불러오는 중…
      </p>
    );
  } else if (load.kind === "error") {
    body = (
      <div className="rounded-2xl border border-line bg-surface p-6">
        <h1 className="text-xl font-semibold text-ink">항목을 불러오지 못했습니다</h1>
        <p className="mt-2 text-sm text-ink-2">{load.message} 잠시 뒤 다시 시도하거나 발표 담당자에게 알려 주세요.</p>
        <Button className="mt-4" onClick={() => setAttempt((n) => n + 1)}>
          <RotateCw aria-hidden />
          다시 불러오기
        </Button>
      </div>
    );
  } else {
    body = <Labeler key={token} token={token} session={load.session} />;
  }

  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-30 border-b border-line bg-bg/90 backdrop-blur supports-[backdrop-filter]:bg-bg/75">
        <div className="mx-auto flex h-14 max-w-[760px] items-center gap-3 px-4 sm:px-6">
          <span className="min-w-0 leading-tight">
            <span className="block truncate text-sm font-semibold text-ink">블라인드 라벨링</span>
            <span className="block truncate text-2xs text-muted">서울 주거 의사결정 워크벤치 · 데이터과학특론 4조</span>
          </span>
          <div className="ml-auto">
            <ThemeToggle />
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-[760px] px-4 pb-16 pt-6 sm:px-6">{body}</main>
    </div>
  );
}

function NoAccess({ invalid }: { invalid: boolean }) {
  return (
    <div className="rounded-2xl border border-line bg-surface p-6">
      <h1 className="text-xl font-semibold text-ink">{invalid ? "이 링크로는 열 수 없습니다" : "개인 라벨링 링크가 필요합니다"}</h1>
      <p className="mt-3 text-sm text-ink-2">
        이 화면은 사람 평가자가 뉴스 제목과 댓글에 라벨을 붙이는 곳입니다. 평가자마다 받은 개인 링크로만 열리며, 각자 자기 시트만 보고 저장합니다.
      </p>
      <p className="mt-2 text-sm text-ink-2">
        {invalid
          ? "링크가 잘렸거나 더 이상 쓰지 않는 링크일 수 있습니다. 받은 주소 전체를 다시 열어 보고, 그래도 안 되면 발표 담당자에게 새 링크를 요청하세요."
          : "받은 링크 전체(주소 끝의 ?t=… 포함)를 그대로 열어 주세요."}
      </p>
      <a href="#/step/0" className="mt-4 inline-block text-sm text-accent underline underline-offset-4">
        발표 화면으로 돌아가기
      </a>
    </div>
  );
}

function Labeler({ token, session }: { token: string; session: LabelSession }) {
  const { items, labels: vocab, guide } = session;
  const copy = COPY[session.domain];
  const [confirmed, setConfirmed] = useState<string[]>(() => items.map((it) => it.label.trim()));
  const [pending, setPending] = useState<Record<string, Pending>>({});
  const [index, setIndex] = useState(() => Math.max(0, nextUnlabeled(items.map((it) => it.label.trim()), items.length - 1)));
  const [last, setLast] = useState<{ n: number; id: string } | null>(null);
  const queue = useRef<Promise<unknown>>(Promise.resolve());

  const total = items.length;
  const done = confirmed.filter(Boolean).length;
  const item = items[index];
  const failed = Object.entries(pending).filter(([, p]) => p.state === "error");

  // Saves run one at a time so a later choice for the same item always lands last on disk.
  const persist = useCallback(
    (i: number, label: string) => {
      const id = items[i].item_id;
      setPending((p) => ({ ...p, [id]: { label, state: "saving" } }));
      queue.current = queue.current.then(() =>
        saveLabel(token, id, label).then(
          () => {
            setConfirmed((c) => c.map((v, j) => (j === i ? label : v)));
            setPending((p) => {
              if (p[id]?.label !== label) return p;
              const rest = { ...p };
              delete rest[id];
              return rest;
            });
          },
          (e: unknown) => {
            const message = e instanceof Error ? e.message : String(e);
            setPending((p) => (p[id]?.label === label ? { ...p, [id]: { label, state: "error", message } } : p));
          },
        ),
      );
    },
    [items, token],
  );

  const choose = useCallback(
    (label: string) => {
      persist(index, label);
      setLast({ n: index + 1, id: items[index].item_id });
      if (index < total - 1) setIndex(index + 1);
    },
    [index, items, persist, total],
  );

  const retryAll = () => {
    for (const [id, p] of failed) persist(items.findIndex((it) => it.item_id === id), p.label);
  };

  const shown = (i: number) => pending[items[i].item_id]?.label ?? confirmed[i];
  const jumpUnlabeled = () => {
    const next = nextUnlabeled(items.map((_, i) => shown(i)), index);
    if (next >= 0) setIndex(next);
  };
  const remaining = items.some((_, i) => !shown(i));

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const target = e.target;
      if (target instanceof HTMLElement && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))) return;
      const label = labelForKey(e.key, vocab);
      if (label) {
        e.preventDefault();
        choose(label);
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        setIndex((i) => Math.max(0, i - 1));
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        setIndex((i) => Math.min(total - 1, i + 1));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [choose, total, vocab]);

  if (!item) {
    return <p className="py-16 text-center text-sm text-muted">이 시트에는 항목이 없습니다.</p>;
  }

  const current = pending[item.item_id];
  const currentLabel = shown(index);
  const lastPending = last ? pending[last.id] : undefined;
  const pct = total ? (100 * done) / total : 0;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-[-0.02em] text-ink">{copy.title}</h1>
        <p className="mt-1 text-sm text-ink-2">평가자 {session.annotator} · 각 항목을 고르면 바로 저장되고 다음 항목으로 넘어갑니다.
          {done === 0 && " 처음이라면 아래의 판단 기준을 먼저 읽어 주세요."}
        </p>
      </div>

      <div>
        <div className="flex items-baseline justify-between text-sm">
          <span className="font-medium text-ink">
            {done} / {total} 저장됨
          </span>
          <span className="text-muted tabular-nums">{pct.toFixed(0)}%</span>
        </div>
        <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-surface-2 ring-1 ring-line" role="progressbar" aria-label="라벨링 진행" aria-valuemin={0} aria-valuemax={total} aria-valuenow={done}>
          <div className="h-full rounded-full bg-accent transition-[width]" style={{ width: `${pct}%` }} />
        </div>
      </div>


      {failed.length > 0 && (
        <div role="alert" className="flex flex-wrap items-center gap-3 rounded-xl border border-caution-line bg-caution-bg px-4 py-3 text-sm text-caution">
          <span className="min-w-0 flex-1">
            저장하지 못한 항목이 {failed.length}개 있습니다. {failed[0][1].message}
          </span>
          <Button size="sm" onClick={retryAll}>
            <RotateCw aria-hidden />
            다시 저장
          </Button>
        </div>
      )}

      <section aria-label={`${index + 1}번째 항목`} className="rounded-2xl border border-line bg-surface p-5 sm:p-7">
        <div className="flex items-center justify-between text-xs text-muted">
          <span className="tabular-nums">
            {index + 1} / {total}
          </span>
          <span className="font-mono">{item.item_id}</span>
        </div>
        <p className="mt-2 text-sm text-ink-2">{copy.question}</p>
        <p lang="ko" className="mt-4 min-h-[5.5rem] whitespace-pre-wrap text-xl font-medium leading-relaxed text-ink sm:text-2xl">
          {displayText(item.text)}
        </p>

        <div className="mt-6 grid grid-cols-3 gap-2 sm:gap-3">
          {vocab.map((label, i) => {
            const selected = currentLabel === label;
            return (
              <button
                key={label}
                type="button"
                onClick={() => choose(label)}
                aria-pressed={selected}
                className={cn(
                  "flex h-16 cursor-pointer flex-col items-center justify-center rounded-xl border text-lg font-semibold transition-colors",
                  selected ? "border-accent bg-accent text-accent-ink" : "border-line-strong bg-surface text-ink hover:bg-surface-2",
                )}
              >
                {label}
                <span className={cn("text-2xs font-normal", selected ? "text-accent-ink/80" : "text-muted")}>키 {i + 1}</span>
              </button>
            );
          })}
        </div>

        <p className="mt-3 min-h-6 text-sm" aria-live="polite">
          {current?.state === "saving" && <span className="text-muted">저장 중…</span>}
          {current?.state === "error" && (
            <span className="inline-flex flex-wrap items-center gap-2 text-danger">
              저장하지 못했습니다.
              <button type="button" className="cursor-pointer underline underline-offset-4" onClick={() => persist(index, current.label)}>
                다시 시도
              </button>
            </span>
          )}
          {!current && confirmed[index] && <span className="text-accent">저장됨 · {confirmed[index]}</span>}
          {!current && !confirmed[index] && <span className="text-muted">아직 고르지 않았습니다.</span>}
        </p>
      </section>

      <div className="flex items-center gap-2">
        <Button onClick={() => setIndex((i) => Math.max(0, i - 1))} disabled={index === 0} aria-label="이전 항목">
          <ChevronLeft aria-hidden />
          이전
        </Button>
        <Button onClick={() => setIndex((i) => Math.min(total - 1, i + 1))} disabled={index === total - 1} aria-label="다음 항목">
          다음
          <ChevronRight aria-hidden />
        </Button>
        <Button variant="ghost" className="ml-auto" onClick={jumpUnlabeled} disabled={!remaining}>
          <SkipForward aria-hidden />
          다음 미라벨
        </Button>
      </div>

      <p className="text-xs text-muted" aria-live="polite">
        {last && (
          <>
            방금 고른 항목({last.n}번):{" "}
            {lastPending?.state === "saving" ? "저장 중…" : lastPending?.state === "error" ? "저장하지 못함" : "저장됨"}
            {" · "}
          </>
        )}
        키보드: 1·2·3으로 고르기, ←/→로 이동
      </p>

      <Disclosure title="판단 기준 보기" defaultOpen={done === 0} className="border-b">
        <div className="space-y-3 text-sm text-ink-2">
          <ul className="list-disc space-y-1.5 pl-5">
            {guide.rules.map((r) => (
              <li key={r}>{r}</li>
            ))}
            <li>{copy.note} 다른 평가자와 상의하지 않습니다.</li>
          </ul>
          {guide.examples.length > 0 && (
            <div>
              <p className="mb-1.5 text-2xs text-muted">예시(설명용으로 만든 문장이며 실제 자료가 아닙니다)</p>
              <ul className="divide-y divide-line rounded-lg border border-line">
                {guide.examples.map((ex) => (
                  <li key={ex.text} className="flex items-baseline justify-between gap-3 px-3 py-2">
                    <span className="min-w-0 text-ink">{ex.text}</span>
                    <span className="shrink-0 font-medium text-ink-2">{ex.label}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </Disclosure>

      {done === total && (
        <div role="status" className="rounded-xl border border-info-line bg-info-bg px-4 py-3 text-sm text-info">
          모든 항목을 저장했습니다. 감사합니다. 바꾸고 싶은 항목이 있으면 이동해서 다시 고르면 바로 덮어씁니다.
        </div>
      )}
    </div>
  );
}
