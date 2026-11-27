import * as Collapsible from "@radix-ui/react-collapsible";
import { ChevronRight } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** Expandable "펼쳐보기" for raw tables and settings (Radix Collapsible). */
export function Disclosure({
  title,
  children,
  defaultOpen = false,
  className,
}: {
  title: ReactNode;
  children: ReactNode;
  defaultOpen?: boolean;
  className?: string;
}) {
  return (
    <Collapsible.Root defaultOpen={defaultOpen} className={cn("group/disc border-t border-line", className)}>
      <Collapsible.Trigger className="flex min-h-11 w-full cursor-pointer items-center gap-2 py-2 text-left text-sm font-medium text-ink-2 hover:text-ink">
        <ChevronRight className="size-4 shrink-0 transition-transform group-data-[state=open]/disc:rotate-90" aria-hidden />
        <span>{title}</span>
      </Collapsible.Trigger>
      <Collapsible.Content className="pb-4">{children}</Collapsible.Content>
    </Collapsible.Root>
  );
}
