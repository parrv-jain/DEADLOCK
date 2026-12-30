import type { ReactNode } from "react";

/** Extra details behind a click, or in full where nobody can click, as on paper. */
export function Fold({
  title,
  open,
  expanded,
  children,
}: {
  title: string;
  open?: boolean;
  expanded?: boolean;
  children: ReactNode;
}) {
  if (expanded) {
    return (
      <div className="mt-3">
        <p className="font-bold">{title}</p>
        {children}
      </div>
    );
  }
  return (
    <details className="mt-3" open={open}>
      <summary className="min-h-8 cursor-pointer font-semibold text-teal">
        {title}
      </summary>
      {children}
    </details>
  );
}
