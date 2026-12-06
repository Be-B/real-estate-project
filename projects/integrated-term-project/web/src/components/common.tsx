import { AlertTriangle, Download, Info } from "lucide-react";
import type { ReactNode } from "react";
import { ReadingGuide } from "@/components/easy";
import { Button } from "@/components/ui/button";
import { Disclosure } from "@/components/ui/disclosure";
import { useWorkbench } from "@/lib/context";
import { downloadText, toCsv } from "@/lib/csv";
import { cn } from "@/lib/utils";

/* ---------- Panel: the one "card" surface; hierarchy comes from title size, not more boxes ---------- */
export function Panel({
  title,
  description,
  actions,
  children,
  className,
  id,
}: {
  title?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  id?: string;
}) {
  return (
    <section id={id} className={cn("min-w-0 rounded-2xl border border-line-strong bg-surface p-4 sm:p-6", className)}>
      {(title || actions) && (
        <header className="-mx-4 mb-5 flex flex-wrap items-start justify-between gap-x-4 gap-y-2 border-b border-line px-4 pb-3.5 sm:-mx-6 sm:px-6">
          <div className="min-w-0 max-w-[68ch]">
            {title && <h3 className="text-lg font-semibold text-ink">{title}</h3>}
            {description && <p className="mt-1 text-sm text-ink-2">{description}</p>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

/* ---------- Caveat: research-integrity notices. Icon + text, never color alone ---------- */
export function Caveat({
  children,
  tone = "caution",
  title,
  className,
}: {
  children: ReactNode;
  tone?: "caution" | "info";
  title?: ReactNode;
  className?: string;
}) {
  const Icon = tone === "caution" ? AlertTriangle : Info;
  return (
    <div
      role="note"
      className={cn(
        "flex gap-3 rounded-r-md border-l-[3px] px-4 py-3 text-sm",
        tone === "caution" ? "border-caution bg-caution-bg text-caution" : "border-info bg-info-bg text-info",
        className,
      )}
    >
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0 space-y-1 leading-relaxed">
        {title && <p className="font-semibold">{title}</p>}
        <div className="text-[0.95em]">{children}</div>
      </div>
    </div>
  );
}

/* ---------- Takeaways: the 2–4 findings of a step, each with its evidence source ---------- */
export interface TakeawayItem {
  figure: ReactNode;
  text: ReactNode;
  source: string;
}

export function Takeaways({ items }: { items: TakeawayItem[] }) {
  return (
    <ol
      aria-label="이 단계의 핵심 관찰"
      className={cn(
        "grid gap-px overflow-hidden rounded-2xl border border-line-strong bg-line",
        items.length >= 6 ? "sm:grid-cols-2 xl:grid-cols-3" : items.length >= 4 ? "sm:grid-cols-2 xl:grid-cols-4" : items.length === 3 ? "md:grid-cols-3" : "sm:grid-cols-2",
      )}
    >
      {items.map((item, i) => (
        <li key={i} className="flex min-w-0 flex-col gap-2 bg-surface p-5">
          <p className="tnum font-serif text-xl font-semibold leading-tight tracking-[-0.015em] text-ink text-balance xl:text-[1.5rem]">{item.figure}</p>
          <p className="text-sm leading-relaxed text-ink-2">{item.text}</p>
          <p className="mt-auto flex gap-1.5 border-t border-line pt-2 text-2xs text-muted">
            <span className="shrink-0 font-semibold">근거</span>
            <span className="min-w-0">{item.source}</span>
          </p>
        </li>
      ))}
    </ol>
  );
}

/* ---------- Stat tile (proportional figures) ---------- */
export function Stat({ label, value, note }: { label: ReactNode; value: ReactNode; note?: ReactNode }) {
  return (
    <div className="min-w-0 rounded-md border border-line-strong bg-surface px-4 py-3">
      <p className="text-xs text-muted">{label}</p>
      <p className="tnum mt-1 font-serif text-xl font-semibold text-ink">{value}</p>
      {note && <p className="mt-0.5 text-2xs text-muted">{note}</p>}
    </div>
  );
}

/* ---------- DataTable: scrolls horizontally inside itself only ---------- */
export interface Column<T> {
  key: string;
  label: ReactNode;
  render?: (row: T) => ReactNode;
  align?: "left" | "right";
  className?: string;
}

export function DataTable<T extends Record<string, unknown>>({
  rows,
  columns,
  caption,
  maxHeight,
  highlight,
}: {
  rows: T[];
  columns: Column<T>[];
  caption?: string;
  maxHeight?: number;
  highlight?: (row: T) => boolean;
}) {
  return (
    <div
      className="max-w-full overflow-auto rounded-md border border-line-strong bg-surface"
      style={maxHeight ? { maxHeight } : undefined}
      tabIndex={0}
      role="region"
      aria-label={caption ?? "데이터 표"}
    >
      <table className="w-full border-collapse text-sm [overflow-wrap:break-word]">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead className="sticky top-0 z-[1] bg-surface-2">
          <tr>
            {columns.map((c) => (
              <th
                key={c.key}
                scope="col"
                className={cn(
                  "whitespace-nowrap border-b border-r border-line-strong px-3 py-2 text-xs font-semibold text-ink-2 last:border-r-0",
                  c.align === "right" ? "text-right" : "text-left",
                )}
              >
                {c.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className={cn("border-b border-line last:border-0", highlight?.(row) && "bg-accent-soft")}>
              {columns.map((c) => {
                const raw = row[c.key];
                const content = c.render ? c.render(row) : formatCell(raw);
                return (
                  <td
                    key={c.key}
                    className={cn(
                      "border-r border-line px-3 py-2 align-top text-ink last:border-r-0",
                      (c.align ?? (typeof raw === "number" ? "right" : "left")) === "right" && "text-right tnum whitespace-nowrap",
                      c.className,
                    )}
                  >
                    {content}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function formatCell(value: unknown): ReactNode {
  if (value === null || value === undefined) return <span className="text-muted">—</span>;
  if (typeof value === "number") {
    if (Number.isInteger(value)) return value.toLocaleString("ko-KR");
    return Math.abs(value) >= 100 ? value.toLocaleString("ko-KR", { maximumFractionDigits: 1 }) : value.toFixed(3);
  }
  if (typeof value === "boolean") return value ? "예" : "아니오";
  if (Array.isArray(value)) return value.map((v) => (typeof v === "number" ? v.toFixed(2) : String(v))).join(", ");
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

/* ---------- Chart block: title as a question/observation, chart, legend, table twin ---------- */
export function ChartBlock({
  title,
  description,
  legend,
  children,
  table,
  tableLabel = "데이터 표 보기",
  footnote,
  howToRead,
}: {
  title: ReactNode;
  description?: ReactNode;
  legend?: ReactNode;
  children: ReactNode;
  table?: ReactNode;
  tableLabel?: string;
  footnote?: ReactNode;
  /** beginner notes: what the axes, marks and reference lines mean */
  howToRead?: ReactNode[];
}) {
  return (
    <figure className="min-w-0">
      <figcaption className="mb-3">
        <p className="font-serif text-[1.0625rem] font-semibold text-ink">{title}</p>
        {description && <p className="mt-0.5 text-sm text-ink-2">{description}</p>}
      </figcaption>
      {howToRead && howToRead.length > 0 && <ReadingGuide items={howToRead} className="mb-3" />}
      {legend && <div className="mb-2">{legend}</div>}
      {children}
      {footnote && <p className="mt-2 text-xs text-muted">{footnote}</p>}
      {table && (
        <Disclosure title={tableLabel} className="mt-3">
          {table}
        </Disclosure>
      )}
    </figure>
  );
}

export function Legend({ items }: { items: { label: string; color: string; kind?: "line" | "dash" | "box" | "dot" }[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-2">
      {items.map((item) => (
        <li key={item.label} className="flex items-center gap-1.5">
          {item.kind === "box" ? (
            <span className="inline-block size-2.5 rounded-[3px]" style={{ background: item.color }} aria-hidden />
          ) : item.kind === "dot" ? (
            <span className="inline-block size-2.5 rounded-full" style={{ background: item.color }} aria-hidden />
          ) : (
            <svg width="18" height="6" aria-hidden>
              <line
                x1="1"
                x2="17"
                y1="3"
                y2="3"
                stroke={item.color}
                strokeWidth="2"
                strokeLinecap="round"
                strokeDasharray={item.kind === "dash" ? "4 3" : undefined}
              />
            </svg>
          )}
          {item.label}
        </li>
      ))}
    </ul>
  );
}

/* ---------- CSV download with run metadata (mirrors csv_for_download) ---------- */
export function DownloadCsv({
  rows,
  filename,
  label = "CSV 내려받기",
  size = "sm",
}: {
  rows: Record<string, unknown>[];
  filename: string;
  label?: string;
  size?: "sm" | "md";
}) {
  const { bundle } = useWorkbench();
  return (
    <Button
      size={size}
      variant="outline"
      disabled={!rows.length}
      onClick={() => downloadText(filename, toCsv(rows, { is_demo: bundle.run.is_demo, run_id: bundle.run.run_id }))}
      title="예시 모드 여부·실행 ID·단위 메타데이터가 열로 함께 들어갑니다."
    >
      <Download aria-hidden />
      {label}
    </Button>
  );
}

export function DownloadJson({ value, filename, label }: { value: unknown; filename: string; label: string }) {
  return (
    <Button
      size="sm"
      variant="outline"
      onClick={() => downloadText(filename, JSON.stringify(value, null, 2), "application/json")}
    >
      <Download aria-hidden />
      {label}
    </Button>
  );
}

export function KeyValueList({ items }: { items: [ReactNode, ReactNode][] }) {
  return (
    <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[max-content_1fr]">
      {items.map(([k, v], i) => (
        <div key={i} className="contents">
          <dt className="text-muted">{k}</dt>
          <dd className="min-w-0 text-ink tnum">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

export function JsonBlock({ value }: { value: unknown }) {
  return (
    <pre className="max-h-96 overflow-auto rounded-md border border-line bg-surface-2 p-3 text-xs leading-relaxed text-ink-2">
      {JSON.stringify(value, null, 2)}
    </pre>
  );
}

export function SectionTitle({ children, id }: { children: ReactNode; id?: string }) {
  return (
    <h3 id={id} className="mt-2 text-xl font-semibold text-ink">
      {children}
    </h3>
  );
}
