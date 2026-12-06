import { cn } from "@/lib/utils";
import { STEP_VERDICTS } from "@/lib/verdicts";

/** The 인주 verdict seal. Red is used for this and the inline verdict mark only. */
export function Seal({ lines, label, size = "md", press = false, className }: { lines: string[]; label: string; size?: "sm" | "md" | "lg"; press?: boolean; className?: string }) {
  return (
    <div role="img" aria-label={label} className={cn("seal", size === "sm" && "seal-sm", size === "lg" && "seal-lg", press && "seal-press", className)}>
      <span aria-hidden>
        {lines.map((l) => (
          <span key={l} className="block">
            {l}
          </span>
        ))}
      </span>
    </div>
  );
}

/** Seal plus its one-line reason, as stamped at the top of each step. */
export function StepVerdictMark({ n, size = "md", className }: { n: number; size?: "sm" | "md" | "lg"; className?: string }) {
  const v = STEP_VERDICTS[n];
  if (!v) return null;
  return (
    <div className={cn("flex items-center gap-4", className)}>
      <Seal lines={v.seal} label={`판정: ${v.seal.join(" ")}`} size={size} press className="shrink-0 [--seal-size:5.5rem] sm:[--seal-size:6.5rem] lg:[--seal-size:8.25rem]" />
      <p className="max-w-[24ch] text-sm leading-snug text-ink-2">
        <span className="mb-0.5 block text-xs font-semibold text-muted">이 단계의 판정</span>
        {v.note}
      </p>
    </div>
  );
}
