import { Building2, CircleCheck, Flag, Hourglass } from "lucide-react";

import { Notice, Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import type { PlanStep, ProgressSummary } from "@/lib/api/schema";
import type { OnAction } from "@/lib/actions";
import { count, date } from "@/lib/format";
import { expectedText, progressFacts, type NameOf } from "@/lib/view";

/** One application that has been handed in and has no result yet. */
export function RunningCard({
  progress,
  step,
  nameOf,
  busy,
  onAction,
}: {
  progress: ProgressSummary;
  /** Absent if the plan does not rely on it. */
  step?: PlanStep;
  nameOf: NameOf;
  busy: boolean;
  onAction: OnAction;
}) {
  const { route, title } = progress;
  const obtained = nameOf(progress.obtains);
  return (
    <li
      data-running={route}
      tabIndex={-1}
      className="scroll-mt-24 rounded-xl border-2 border-dashed border-amber/60 bg-card p-4 shadow-card sm:p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="text-xl font-bold">
          {step && (
            <span className="font-mono text-muted-foreground">
              <span className="sr-only">Step </span>
              {step.number}{" "}
            </span>
          )}
          {obtained}
        </h3>
        <span className="flex flex-wrap gap-2">
          {step?.is_goal && (
            <Status tone="good" icon={Flag}>
              Your goal
            </Status>
          )}
          <Status tone="pending" icon={Hourglass}>
            In progress, not here yet
          </Status>
        </span>
      </div>
      <p className="mt-1 text-lg">{title}</p>
      <p className="mt-1 flex items-start gap-2 text-muted-foreground">
        <Building2 className="mt-1 size-4 shrink-0" aria-hidden />
        {progress.office}
      </p>
      <RunningFacts progress={progress} />
      <RunningActions
        route={route}
        title={title}
        obtained={obtained}
        busy={busy}
        onAction={onAction}
      />
    </li>
  );
}

export function RunningFacts({ progress }: { progress: ProgressSummary }) {
  return (
    <div className="mt-3 space-y-3">
      {progress.is_overdue ? (
        <Notice tone="pending" title="Later than expected">
          {expectedText(progress)} Ask the office how it stands, then update the
          progress here.
        </Notice>
      ) : (
        <p>{expectedText(progress)}</p>
      )}
      <p className="text-muted-foreground">
        {[
          `Applied on ${date(progress.started_on)}${progress.days_so_far ? `, ${count(progress.days_so_far, "day")} ago` : ""}`,
          ...progressFacts(progress),
        ].join(" · ")}
      </p>
      {progress.note && (
        <Notice title="Your plan does not rely on this application">
          {progress.note}
        </Notice>
      )}
    </div>
  );
}

export function RunningActions({
  route,
  title,
  obtained,
  busy,
  onAction,
}: {
  route: string;
  title: string;
  obtained: string;
  busy: boolean;
  onAction: OnAction;
}) {
  return (
    <div className="mt-4 flex flex-wrap gap-2">
      <Button
        disabled={busy}
        onClick={() => onAction("recovered", route)}
        aria-label={`I have received it: ${obtained}`}
      >
        <CircleCheck aria-hidden />I have received it
      </Button>
      <Button
        variant="outline"
        disabled={busy}
        onClick={() => onAction("progress", route)}
        aria-label={`Update progress: ${title}`}
      >
        Update progress
      </Button>
      <Button
        variant="destructive"
        disabled={busy}
        onClick={() => onAction("refused", route)}
        aria-label={`Office refused: ${title}`}
      >
        Office refused
      </Button>
      <Button
        variant="ghost"
        disabled={busy}
        onClick={() => onAction("stop", route)}
        aria-label={`Stop or undo: ${title}`}
      >
        Stop or undo
      </Button>
      <Button
        variant="ghost"
        onClick={() => onAction("requirements", route)}
        aria-label={`View requirements: ${title}`}
      >
        View requirements
      </Button>
    </div>
  );
}
