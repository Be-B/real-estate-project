import * as ToggleGroup from "@radix-ui/react-toggle-group";
import { cn } from "@/lib/utils";

/** Single-choice segmented control (Radix ToggleGroup) that never deselects. */
export function Segmented({
  value,
  onValueChange,
  options,
  label,
  className,
}: {
  value: string;
  onValueChange: (v: string) => void;
  options: { value: string; label: string }[];
  label: string;
  className?: string;
}) {
  return (
    <div className={cn("flex min-w-0 flex-col gap-1", className)}>
      <span className="text-2xs font-medium text-muted" id={`seg-${label}`}>
        {label}
      </span>
      <ToggleGroup.Root
        type="single"
        value={value}
        aria-labelledby={`seg-${label}`}
        onValueChange={(v) => v && onValueChange(v)}
        className="inline-flex min-h-11 w-full overflow-hidden rounded-md border border-line-strong bg-surface"
      >
        {options.map((o) => (
          <ToggleGroup.Item
            key={o.value}
            value={o.value}
            className="flex-1 cursor-pointer whitespace-nowrap border-r border-line px-3 py-1.5 text-sm leading-tight last:border-r-0 max-sm:whitespace-normal max-sm:px-2 text-ink-2 hover:bg-surface-2 hover:text-ink focus-visible:-outline-offset-2 data-[state=on]:bg-accent-soft data-[state=on]:font-semibold data-[state=on]:text-ink data-[state=on]:shadow-[inset_0_-3px_0_var(--accent)]"
          >
            {o.label}
          </ToggleGroup.Item>
        ))}
      </ToggleGroup.Root>
    </div>
  );
}
