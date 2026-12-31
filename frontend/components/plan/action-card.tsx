import { Building2, CircleCheck, Flag, Send } from "lucide-react";
import type { ReactNode } from "react";

import { Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Fold } from "@/components/ui/fold";
import type { OnAction } from "@/lib/actions";
import type { PlanStep } from "@/lib/api/schema";
import { list } from "@/lib/format";
import { RULE_STATUS } from "@/lib/labels";
import { stepMetrics } from "@/lib/rules";
import { endText, startText, type NameOf } from "@/lib/view";

/** One application, shaped like a queue token: when on the stub, what on the card. */
export function ActionCard({
  step,
  waitsFor,
  nameOf,
  fictional,
  busy,
  link,
  onAction,
}: {
  step: PlanStep;
  /** For example "steps 1 and 2", or null if everything needed is there. */
  waitsFor: string | null;
  nameOf: NameOf;
  fictional: boolean;
  busy: boolean;
  /** The official page to go to, if there is one. */
  link?: ReactNode;
  onAction: OnAction;
}) {
  const now = step.bucket === "do_now";
  const obtained = nameOf(step.obtains);
  return (
    <li
      data-step={step.route}
      tabIndex={-1}
      className={`flex scroll-mt-24 flex-col rounded-xl border bg-card shadow-card sm:flex-row ${now ? "border-teal/50" : ""}`}
    >
      <div className="token-stub flex shrink-0 items-center gap-3 px-4 py-2 max-sm:border-r-0 max-sm:[border-bottom:2px_dashed_var(--border)] sm:w-32 sm:flex-col sm:justify-center sm:gap-1 sm:px-2 sm:text-center">
        <span
          className={`font-mono text-3xl font-bold sm:text-4xl ${now ? "text-teal" : "text-muted-foreground"}`}
        >
          <span className="sr-only">Step </span>
          {step.number}
        </span>
        <span className="text-sm font-semibold">
          {startText(step)}
          <span className="font-normal text-muted-foreground sm:block">
            {" "}
            {endText(step)}
          </span>
        </span>
      </div>

      <div className="min-w-0 flex-1 p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <h3 className="text-xl font-bold">{obtained}</h3>
          {step.is_goal && (
            <Status tone="good" icon={Flag}>
              Your goal
            </Status>
          )}
        </div>
        <p className="mt-1 text-lg">{step.title}</p>
        <p className="mt-1 flex items-start gap-2 text-muted-foreground">
          <Building2 className="mt-1 size-4 shrink-0" aria-hidden />
          {step.office}
        </p>

        {waitsFor && (
          <p className="mt-3">
            <strong>First: </strong>
            {waitsFor}
            {step.order_in_day > 1 && ", then this on the same day"}
          </p>
        )}
        <p className={waitsFor ? "mt-1" : "mt-3"}>
          <strong>Bring: </strong>
          {step.uses.length
            ? [...new Set(step.uses.flatMap((use) => use.items))]
                .map(nameOf)
                .join(", ")
            : "nothing"}
        </p>
        {step.instructions.length > 0 && (
          <ul className="mt-2 list-disc pl-5">
            {step.instructions.map((instruction) => (
              <li key={instruction}>{instruction}</li>
            ))}
          </ul>
        )}
        <Fold title="Why this step is here">
          <p className="mt-1 text-muted-foreground">
            {step.explanation}{" "}
            {step.uses
              .filter((use) => use.purpose)
              .map((use) => `${use.purpose}: ${list(use.items.map(nameOf))}.`)
              .join(" ")}
          </p>
        </Fold>
        <p className="mt-3 text-muted-foreground">
          {stepMetrics(step).join(" · ")} ·{" "}
          {fictional ? "Fictional rule" : RULE_STATUS[step.rule_status]}
        </p>

        <StepActions
          step={step}
          obtained={obtained}
          busy={busy}
          link={link}
          onAction={onAction}
        />
      </div>
    </li>
  );
}

/** What can be reported about a step. Only one that can start now can be started. */
export function StepActions({
  step,
  obtained,
  busy,
  link,
  onAction,
}: {
  step: PlanStep;
  obtained: string;
  busy: boolean;
  link?: ReactNode;
  onAction: OnAction;
}) {
  const { route, title } = step;
  const now = step.bucket === "do_now";
  const applied = (
    <Button
      key="start"
      variant={step.is_immediate ? "outline" : "default"}
      disabled={busy}
      onClick={() => onAction("start", route)}
      aria-label={`I have applied: ${title}`}
    >
      <Send aria-hidden />I have applied
    </Button>
  );
  const recovered = (
    <Button
      key="recovered"
      variant={step.is_immediate ? "default" : "outline"}
      disabled={busy}
      onClick={() => onAction("recovered", route)}
      aria-label={`Mark as recovered: ${obtained}`}
    >
      <CircleCheck aria-hidden />
      Mark as recovered
    </Button>
  );
  return (
    <div className="mt-4 space-y-3">
      {now && (
        <div className="flex flex-wrap gap-2">
          {step.is_immediate ? [recovered, applied] : [applied, recovered]}
          {link}
        </div>
      )}
      <div className="flex flex-wrap gap-2 border-t pt-3">
      <Button
        variant="destructive"
        size="sm"
        disabled={busy}
        onClick={() => onAction("refused", route)}
        aria-label={`Office refused: ${title}`}
      >
        Office refused
      </Button>
      <Button
        variant="ghost"
        size="sm"
        onClick={() => onAction("requirements", route)}
        aria-label={`View requirements: ${title}`}
      >
        View requirements
      </Button>
      <Button
        variant="ghost"
        size="sm"
        onClick={() => onAction("source", route)}
        aria-label={`View source: ${title}`}
      >
        View source
      </Button>
      </div>
    </div>
  );
}
