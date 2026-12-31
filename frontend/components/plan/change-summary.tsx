import { ArrowRight, LockKeyhole, RefreshCw } from "lucide-react";
import type { Ref } from "react";

import { Button } from "@/components/ui/button";
import type {
  DeadlockResult,
  PlanChanges,
  PreviousPlan,
} from "@/lib/api/schema";
import type { Session } from "@/lib/session";
import { list } from "@/lib/format";
import { REMOVALS } from "@/lib/labels";
import { amount, changeText, type NameOf } from "@/lib/view";

/** Before and after, exactly as the backend compared them. */
export function ChangeSummary({
  latest,
  headline,
  deadlocks,
  nameOf,
  goalsPlanned,
  onDismiss,
  ref,
}: {
  latest: NonNullable<Session["latest"]>;
  headline: string;
  /** The deadlocks there are now, if any. */
  deadlocks: DeadlockResult[];
  nameOf: NameOf;
  /** How many goals the new plan covers. */
  goalsPlanned: number;
  onDismiss: () => void;
  ref?: Ref<HTMLElement>;
}) {
  const { changes, previous, label } = latest;
  return (
    <section
      ref={ref}
      tabIndex={-1}
      aria-labelledby="changes"
      className="scroll-mt-4 overflow-hidden rounded-xl border-2 border-navy bg-card shadow-lift"
    >
      <div className="on-navy flex flex-wrap items-center gap-3 bg-navy px-4 py-3 text-white sm:px-6">
        <RefreshCw className="size-6 shrink-0 text-mint" aria-hidden />
        <div className="min-w-0 flex-1 basis-52">
          <h2 id="changes" className="text-xl font-bold">
            {isQuiet(changes)
              ? "Your steps stay the same"
              : "Your plan has changed"}
          </h2>
          <p className="text-navy-muted">{label}</p>
        </div>
        <Button variant="mint" size="sm" onClick={onDismiss}>
          Got it
        </Button>
      </div>
      <div className="px-4 pb-5 sm:px-6">
        <Changes
          changes={changes}
          previous={previous}
          headline={headline}
          deadlocks={deadlocks}
          nameOf={nameOf}
          goalsPlanned={goalsPlanned}
        />
      </div>
    </section>
  );
}

const goalChanges = (changes: PlanChanges) =>
  [
    ["Recovered", changes.goals_reached],
    ["Within reach again", changes.goals_unlocked],
    ["Now on hold", changes.goals_blocked],
    ["Added", changes.goals_added],
    ["Dropped", changes.goals_dropped],
  ] as const;

const isQuiet = (changes: PlanChanges) =>
  !goalChanges(changes).some(([, items]) => items.length) &&
  !changes.removed_actions.length &&
  !changes.added_actions.length &&
  !changes.moved_actions.length;

export function Changes({
  changes,
  previous,
  headline,
  deadlocks,
  nameOf,
  goalsPlanned,
}: {
  changes: PlanChanges;
  previous: PreviousPlan;
  headline: string;
  deadlocks: DeadlockResult[];
  nameOf: NameOf;
  goalsPlanned?: number;
}) {
  const goalsBefore = previous.plan?.goals.length ?? 0;
  const { before_is_minimum, after_is_minimum } = changes.remaining_days;
  const datesAreOpen = before_is_minimum || after_is_minimum;
  const rows = [
    { title: "Time left", unit: "days", values: changes.remaining_days },
    { title: "Fees left", unit: "cost", values: changes.remaining_cost_paise },
    { title: "Visits left", unit: "visits", values: changes.remaining_visits },
  ] as const;
  return (
    <>
      <p className="mt-2 text-muted-foreground">
        {previous.headline === headline ? (
          headline
        ) : (
          <>
            <s>{previous.headline}</s> <span className="text-ink">{headline}</span>
          </>
        )}
      </p>
      <div className="mt-4 grid gap-6 lg:grid-cols-2">
        <table className="w-full self-start text-left">
          <thead>
            <tr className="text-sm text-muted-foreground">
              <th className="pb-1 font-semibold">
                <span className="sr-only">Measure</span>
              </th>
              <th className="pb-1 font-semibold">Before</th>
              <th className="pb-1 font-semibold">After</th>
              <th className="pb-1 font-semibold">Change</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ title, unit, values }) => (
              <tr key={title} className="border-t">
                <th className="py-2 pr-2 font-semibold">{title}</th>
                <td className="py-2 pr-2">
                  {amount(unit, values.before, values.before_is_minimum)}
                </td>
                <td className="py-2 pr-2 font-bold">
                  {amount(unit, values.after, values.after_is_minimum)}
                </td>
                <td className="py-2">{changeText(unit, values)}</td>
              </tr>
            ))}
            {goalsPlanned !== undefined && (
              <tr className="border-t">
                <th className="py-2 pr-2 font-semibold">Goals in the plan</th>
                <td className="py-2 pr-2">{goalsBefore}</td>
                <td className="py-2 pr-2 font-bold">{goalsPlanned}</td>
                <td className="py-2">
                  {goalsPlanned === goalsBefore
                    ? "Same"
                    : `${Math.abs(goalsPlanned - goalsBefore)} ${goalsPlanned > goalsBefore ? "more" : "fewer"}`}
                </td>
              </tr>
            )}
          </tbody>
          {!changes.same_goals_planned && (
            <caption className="caption-bottom pt-2 text-left text-sm text-muted-foreground">
              The two plans cover different goals, so less is not always better.
            </caption>
          )}
        </table>
        <ul className="space-y-2">
          {deadlocks.map((deadlock) => (
            <li key={deadlock.id} className="font-bold text-red">
              <LockKeyhole className="mr-1.5 inline size-5" aria-hidden />
              Genuine deadlock: {list(deadlock.items.map(nameOf))}
            </li>
          ))}
          {isQuiet(changes) && <li>No step was added, removed or moved.</li>}
          {changes.notifications
            .filter((note) => note.kind === "progress")
            .map((note) => (
              <li key={note.text}>{note.text}</li>
            ))}
          {goalChanges(changes).map(([title, items]) =>
            items.length ? (
              <li key={title}>
                <strong>{title}: </strong>
                {list(items.map(nameOf))}
              </li>
            ) : null,
          )}
          {changes.removed_actions.map((action) => (
            <li key={action.route}>
              <strong>Out: </strong>
              {action.title} ({REMOVALS[action.reason]})
            </li>
          ))}
          {changes.added_actions.map((action) => (
            <li key={action.route}>
              <strong className="text-teal">New: </strong>
              {action.title}
            </li>
          ))}
          {after_is_minimum && (
            <li className="text-muted-foreground">
              Nobody knows when an application in progress ends, so the dates
              after it are open.
            </li>
          )}
          {!datesAreOpen && changes.moved_actions.map((action) => (
            <li key={action.route} className="text-muted-foreground">
              {action.title}: day {action.start_day_before}{" "}
              {action.start_day_before !== action.start_day_after ? (
                <>
                  <ArrowRight className="inline size-4" aria-label="to" /> day{" "}
                  {action.start_day_after}
                </>
              ) : action.order_in_day_after < action.order_in_day_before ? (
                "as before, but earlier that day"
              ) : (
                "as before, but later that day"
              )}
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}
