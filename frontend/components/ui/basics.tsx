import {
  CircleAlert,
  CircleCheck,
  CircleSlash,
  Clock,
  Info,
  LoaderCircle,
  LockKeyhole,
  type LucideIcon,
} from "lucide-react";
import type { ComponentProps, ReactNode } from "react";

import { Button } from "@/components/ui/button";
import type { ApiProblem } from "@/lib/api/client";
import type { Tone } from "@/lib/labels";
import { cn } from "@/lib/utils";

const TONES: Record<Tone, { style: string; icon: LucideIcon }> = {
  good: { style: "border-teal/30 bg-teal-soft text-teal", icon: CircleCheck },
  pending: { style: "border-amber/30 bg-amber-soft text-amber", icon: Clock },
  blocked: { style: "border-red/30 bg-red-soft text-red", icon: CircleSlash },
  deadlock: { style: "border-red bg-red text-white", icon: LockKeyhole },
  neutral: { style: "border-border bg-muted text-ink", icon: Info },
};

/** A short status. Always an icon and words, never colour alone. */
export function Status({
  tone,
  icon,
  children,
  className,
}: {
  tone: Tone;
  icon?: LucideIcon;
  children: ReactNode;
  className?: string;
}) {
  const Icon = icon ?? TONES[tone].icon;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-sm font-semibold",
        TONES[tone].style,
        className,
      )}
    >
      <Icon className="size-4 shrink-0" aria-hidden />
      {children}
    </span>
  );
}

const TILES = {
  teal: "bg-teal-soft text-teal",
  amber: "bg-amber-soft text-amber",
  red: "bg-red-soft text-red",
  plum: "bg-plum-soft text-plum",
  neutral: "bg-muted text-ink",
  navy: "bg-navy-raised text-mint",
};
export type TileTone = keyof typeof TILES;

/** An icon on a small coloured square. Decoration only: the words beside it say what is meant. */
export function IconTile({
  icon: Icon,
  tone = "teal",
  className,
}: {
  icon: LucideIcon;
  tone?: TileTone;
  className?: string;
}) {
  return (
    <span
      aria-hidden
      className={cn(
        "grid size-11 shrink-0 place-items-center rounded-lg print:hidden",
        TILES[tone],
        className,
      )}
    >
      <Icon className="size-5" />
    </span>
  );
}

export function Panel({ className, ...props }: ComponentProps<"section">) {
  return (
    <section
      className={cn(
        "rounded-xl border bg-card p-4 shadow-card sm:p-6",
        className,
      )}
      {...props}
    />
  );
}

export function Notice({
  tone = "neutral",
  title,
  children,
  action,
}: {
  tone?: Exclude<Tone, "deadlock">;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  const Icon = TONES[tone].icon;
  return (
    <div
      className={cn(
        "flex flex-wrap items-start gap-3 rounded-lg border p-4",
        TONES[tone].style,
      )}
    >
      <Icon className="mt-0.5 size-5 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1 basis-60">
        <p className="font-bold">{title}</p>
        {children && <div className="mt-1 text-ink">{children}</div>}
      </div>
      {action}
    </div>
  );
}

export function Problem({
  problem,
  onRetry,
  onReload,
  onDismiss,
  note,
}: {
  problem: ApiProblem;
  onRetry?: () => void;
  /** Shows what is saved now, in place of what is on the screen. */
  onReload?: () => void;
  onDismiss?: () => void;
  note?: string;
}) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-start gap-3 rounded-lg border border-red/40 bg-red-soft p-4"
    >
      <CircleAlert className="mt-0.5 size-5 shrink-0 text-red" aria-hidden />
      <div className="min-w-0 flex-1 basis-60">
        <p className="font-bold text-red">{problem.message}</p>
        {problem.details.length > 0 && (
          <ul className="mt-1 list-disc pl-5">
            {problem.details.map((detail) => (
              <li key={detail}>{detail}</li>
            ))}
          </ul>
        )}
        {note && <p className="mt-1">{note}</p>}
      </div>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
      {onReload && (
        <Button variant="outline" size="sm" onClick={onReload}>
          Load the newest version
        </Button>
      )}
      {onDismiss && (
        <Button variant="ghost" size="sm" onClick={onDismiss}>
          Dismiss
        </Button>
      )}
    </div>
  );
}

export function Loading({ children }: { children: ReactNode }) {
  return (
    <p
      role="status"
      className="flex items-center gap-3 py-10 text-muted-foreground"
    >
      <LoaderCircle className="size-5 animate-spin text-teal" aria-hidden />
      {children}
    </p>
  );
}

export function PageTitle({
  title,
  kicker,
  children,
}: {
  title: string;
  /** A few words above the title that say which part of the app this is. */
  kicker?: string;
  children?: ReactNode;
}) {
  return (
    <div className="max-w-3xl">
      {kicker && <p className="mb-1 font-semibold text-teal">{kicker}</p>}
      <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{title}</h1>
      {children && (
        <div className="mt-3 text-lg text-muted-foreground">{children}</div>
      )}
    </div>
  );
}
