import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

const badge = cva("inline-flex items-center gap-1 rounded-sm border px-1.5 py-0.5 text-2xs font-semibold whitespace-nowrap", {
  variants: {
    tone: {
      neutral: "border-line-strong bg-surface-2 text-ink-2",
      accent: "border-accent/40 bg-accent-soft text-accent",
      caution: "border-caution-line bg-caution-bg text-caution",
      info: "border-info-line bg-info-bg text-info",
    },
  },
  defaultVariants: { tone: "neutral" },
});

export function Badge({ className, tone, ...props }: ComponentProps<"span"> & VariantProps<typeof badge>) {
  return <span className={cn(badge({ tone }), className)} {...props} />;
}
