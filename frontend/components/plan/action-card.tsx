import { Building2, CircleCheck, Flag } from "lucide-react";

import { Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import type { PlanStep } from "@/lib/api/schema";
import { count, rupees } from "@/lib/format";
import { RULE_STATUS } from "@/lib/labels";
import { dayText, type NameOf } from "@/lib/view";

export type StepAction = "recovered" | "refused" | "requirements" | "source";

/** An estimate is always recognisable as one, also when it is zero. */
const roughly = (text: string, basis: string) =>
  basis === "estimate" ? `about ${text}` : text;
const none = (what: string, basis: string) =>
  basis === "estimate" ? `no ${what} (estimate)` : `no ${what}`;

/** One application, shaped like a queue token: when on the stub, what on the card. */
export function ActionCard({
  step,
  nameOf,
  fictional,
  busy,
  onAction,
}: {
  step: PlanStep;
  nameOf: NameOf;
  fictional: boolean;
  busy: boolean;
  onAction: (action: StepAction, step: PlanStep) => void;
}) {
  const now = step.bucket === "do_now";
  const obtained = nameOf(step.obtains);
  return (
    <li className="flex flex-col rounded-xl border bg-card shadow-card sm:flex-row">
      <div className="token-stub flex shrink-0 items-center gap-3 px-4 py-2 max-sm:border-r-0 max-sm:[border-bottom:2px_dashed_var(--border)] sm:w-28 sm:flex-col sm:justify-center sm:gap-1 sm:px-2 sm:text-center">
        <span
          className={`font-mono text-3xl font-bold sm:text-4xl ${now ? "text-teal" : "text-muted-foreground"}`}
        >
          <span className="sr-only">Step </span>
          {step.number}
        </span>
        <span className="text-sm font-semibold">
          {dayText(step.start_day)}
          <span className="font-normal text-muted-foreground sm:block">
            {" "}
            to day {step.finish_day}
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

        <p className="mt-3">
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
        <p className="mt-3 text-muted-foreground">
          {[
            roughly(count(step.duration_days, "day"), step.duration_basis),
            step.fee_paise
              ? roughly(rupees(step.fee_paise), step.fee_basis)
              : none("fee", step.fee_basis),
            step.visits
              ? roughly(count(step.visits, "visit"), step.visits_basis)
              : none("visit", step.visits_basis),
          ].join(" · ")}{" "}
          ·{" "}
          {fictional ? "Fictional rule" : RULE_STATUS[step.rule_status]}
        </p>

        <div className="mt-4 flex flex-wrap gap-2">
          {now && (
            <Button
              disabled={busy}
              onClick={() => onAction("recovered", step)}
              aria-label={`Mark as recovered: ${obtained}`}
            >
              <CircleCheck aria-hidden />
              Mark as recovered
            </Button>
          )}
          <Button
            variant="destructive"
            disabled={busy}
            onClick={() => onAction("refused", step)}
            aria-label={`Office refused: ${step.title}`}
          >
            Office refused
          </Button>
          <Button
            variant="ghost"
            onClick={() => onAction("requirements", step)}
            aria-label={`View requirements: ${step.title}`}
          >
            View requirements
          </Button>
          <Button
            variant="ghost"
            onClick={() => onAction("source", step)}
            aria-label={`View source: ${step.title}`}
          >
            View source
          </Button>
        </div>
      </div>
    </li>
  );
}
