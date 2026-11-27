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
        className="inline-flex min-h-11 w-full rounded-lg border border-line-strong bg-surface-2 p-1"
      >
        {options.map((o) => (
          <ToggleGroup.Item
            key={o.value}
            value={o.value}
            className="flex-1 cursor-pointer whitespace-nowrap rounded-md px-3 py-1.5 text-sm leading-tight max-sm:whitespace-normal max-sm:px-2 text-ink-2 hover:text-ink data-[state=on]:bg-surface data-[state=on]:font-semibold data-[state=on]:text-ink data-[state=on]:shadow-[0_1px_2px_rgb(0_0_0/0.12)]"
          >
            {o.label}
          </ToggleGroup.Item>
        ))}
      </ToggleGroup.Root>
    </div>
  );
}
