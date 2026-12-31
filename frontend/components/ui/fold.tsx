import { ChevronRight } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** Extra details behind a click, or in full where nobody can click, as on paper. */
export function Fold({
  title,
  open,
  expanded,
  className = "mt-3",
  children,
}: {
  title: ReactNode;
  open?: boolean;
  expanded?: boolean;
  className?: string;
  children: ReactNode;
}) {
  if (expanded) {
    return (
      <div className={className}>
        <p className="font-bold">{title}</p>
        {children}
      </div>
    );
  }
  return (
    <details className={cn("group/fold", className)} open={open}>
      <summary className="fold inline-flex min-h-8 cursor-pointer items-center gap-1 rounded-md font-semibold text-teal hover:underline">
        <ChevronRight
          className="size-4 shrink-0 transition-transform group-open/fold:rotate-90"
          aria-hidden
        />
        {title}
      </summary>
      {children}
    </details>
  );
}
