import { Check } from "lucide-react";
import { useState } from "react";

import { PreferencePicker } from "@/components/preference-picker";
import { Notice, Panel, Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import type {
  Objective,
  Plan,
  PlanResponse,
  Preferences,
} from "@/lib/api/schema";
import { count, list, rupees } from "@/lib/format";
import { cn } from "@/lib/utils";
import { OBJECTIVES, SOLVER } from "@/lib/labels";
import { planTime, winsOn, type NameOf } from "@/lib/view";

/** Compares the plans of one reply. Fewer than three plans means that several goals coincide. */
export function Alternatives({
  response,
  nameOf,
  busy,
  onChange,
}: {
  response: PlanResponse;
  nameOf: NameOf;
  busy: boolean;
  onChange: (preferences: Preferences) => void;
}) {
  const { result, preferences } = response;
  const [draft, setDraft] = useState(preferences);
  const weights = draft.weights;
  const unweighted =
    draft.objective === "balanced" &&
    !(weights.time || weights.cost || weights.visits);
  const same = JSON.stringify(draft) === JSON.stringify(preferences);
  const failed = result.solver_runs.filter(
    ([, report]) => !["optimal", "feasible"].includes(report.status),
  );
  return (
    <div className="space-y-6">
      {result.plan ? (
        <section aria-labelledby="compare">
          <h2 id="compare" className="text-2xl font-bold">
            {result.alternatives.length
              ? `${result.alternatives.length + 1} plans to choose from`
              : "One plan is best on everything we compared"}
          </h2>
          {!result.plan.is_complete && (
            <p className="mt-1 text-muted-foreground">
              Every plan here covers only the goals that are within reach.
            </p>
          )}
          <Comparison
            response={response}
            busy={busy}
            onUse={(objective) => onChange({ ...preferences, objective })}
          />
          <h3 className="mt-8 text-xl font-bold">The plans in detail</h3>
          <ul className="mt-3 grid gap-4 md:grid-cols-2">
            {[result.plan, ...result.alternatives].map((plan, index) => (
              <PlanOption
                key={plan.steps.map((step) => step.route).join()}
                plan={plan}
                current={index === 0}
                nameOf={nameOf}
                busy={busy}
                onUse={() =>
                  onChange({ ...preferences, objective: winsOn(plan)[0] })
                }
              />
            ))}
          </ul>
        </section>
      ) : (
        <Notice title="There is no plan to compare yet">
          See “On hold” for what is missing.
        </Notice>
      )}
      {failed.length > 0 && (
        <Notice tone="pending" title="Not every comparison finished">
          {failed.map(([objective, report]) => (
            <p key={objective}>
              {OBJECTIVES[objective].title}: {SOLVER[report.status].text}
            </p>
          ))}
        </Notice>
      )}
      <Panel aria-labelledby="preference">
        <h2 id="preference" className="mb-4 text-xl font-bold">
          Change what matters most
        </h2>
        <PreferencePicker value={draft} onChange={setDraft} />
        {unweighted && (
          <p role="alert" className="mt-3 font-semibold text-red">
            Give at least one of them some weight.
          </p>
        )}
        <Button
          className="mt-4"
          disabled={busy || same || unweighted}
          onClick={() => onChange(draft)}
        >
          Make a new plan
        </Button>
      </Panel>
    </div>
  );
}

/** One row for each thing that can matter most, with what the solver found for it. */
function Comparison({
  response,
  busy,
  onUse,
}: {
  response: PlanResponse;
  busy: boolean;
  onUse: (objective: Objective) => void;
}) {
  const { result, preferences } = response;
  const plans = [result.plan!, ...result.alternatives];
  const runs = new Map(result.solver_runs);
  const lowest = {
    days: Math.min(...plans.map((plan) => plan.totals.elapsed_days)),
    cost: Math.min(...plans.map((plan) => plan.totals.cost_paise)),
    visits: Math.min(...plans.map((plan) => plan.totals.visits)),
  };
  const open = plans.some((plan) => plan.open_ended.length > 0);
  return (
    <div className="mt-4 overflow-x-auto rounded-xl border bg-card shadow-card">
      <table className="w-full text-left max-sm:text-sm">
        <thead className="bg-muted text-sm">
          <tr>
            {["What matters most", "Time", "Fees", "Visits", "Result"].map(
              (title) => (
                <th key={title} scope="col" className={cn(
                    "px-2 py-2 font-semibold sm:px-4",
                    // On a phone it stands below the name instead.
                    title === "Result" && "max-sm:hidden",
                  )}
                >
                  {title}
                </th>
              ),
            )}
          </tr>
        </thead>
        <tbody>
          {(Object.keys(OBJECTIVES) as Objective[]).map((objective) => {
            const plan =
              plans.find((entry) => entry.objective === objective) ??
              plans.find((entry) => winsOn(entry).includes(objective));
            const run = runs.get(objective);
            const chosen = preferences.objective === objective;
            const cell = (text: string, best: boolean) => (
              <td className={cn("px-2 py-3 sm:px-4", best && "font-bold text-teal")}>
                {text}
                {best && <span className="block text-xs">lowest here</span>}
              </td>
            );
            return (
              <tr key={objective} className={cn("border-t", chosen && "bg-teal-soft")}>
                <th scope="row" className="px-2 py-3 font-bold sm:px-4">
                  {OBJECTIVES[objective].title}
                  {chosen && (
                    <span className="block text-sm font-normal">Your choice</span>
                  )}
                  {plan && (
                    <span className="block text-xs font-normal sm:hidden">
                      {SOLVER[plan.solver.status].title}
                    </span>
                  )}
                </th>
                {plan ? (
                  <>
                    {cell(
                      planTime(plan),
                      !open && plan.totals.elapsed_days === lowest.days,
                    )}
                    {cell(
                      rupees(plan.totals.cost_paise),
                      plan.totals.cost_paise === lowest.cost,
                    )}
                    {cell(
                      String(plan.totals.visits),
                      plan.totals.visits === lowest.visits,
                    )}
                    <td className="px-4 py-3 text-sm max-sm:hidden">
                      {SOLVER[plan.solver.status].title}
                    </td>
                  </>
                ) : (
                  <td colSpan={4} className="px-2 py-2 sm:px-4">
                    <span className="flex flex-wrap items-center gap-x-4 gap-y-1">
                      <span className="text-muted-foreground">
                        {!run
                          ? "Not worked out yet."
                          : run.status === "optimal"
                            ? "No separate plan shown."
                            : "No plan is proven best for this."}
                      </span>
                      {!run && (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy}
                          onClick={() => onUse(objective)}
                        >
                          Work it out
                        </Button>
                      )}
                    </span>
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function PlanOption({
  plan,
  current,
  nameOf,
  busy,
  onUse,
}: {
  plan: Plan;
  current: boolean;
  nameOf: NameOf;
  busy: boolean;
  onUse: () => void;
}) {
  const best = winsOn(plan).map((objective) => OBJECTIVES[objective].title);
  return (
    <li
      className={`flex flex-col rounded-xl border bg-card p-4 shadow-card sm:p-5 ${current ? "border-2 border-teal" : ""}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h4 className="text-xl font-bold">{list(best)}</h4>
        {current && (
          <Status tone="good" icon={Check}>
            Your plan
          </Status>
        )}
      </div>
      <dl className="mt-3 grid grid-cols-3 gap-3">
        {[
          ["Time", planTime(plan)],
          ["Fees", rupees(plan.totals.cost_paise)],
          ["Visits", String(plan.totals.visits)],
        ].map(([title, value]) => (
          <div key={title}>
            <dt className="text-sm font-semibold text-muted-foreground">
              {title}
            </dt>
            <dd className="text-xl font-bold">{value}</dd>
          </div>
        ))}
      </dl>
      {plan.trade_off && <p className="mt-3">{plan.trade_off}</p>}
      <details className="mt-3">
        <summary className="min-h-8 cursor-pointer font-semibold text-teal">
          {count(plan.steps.length, "step")}
        </summary>
        <ol className="mt-1 list-decimal space-y-1 pl-6">
          {plan.steps.map((step) => (
            <li key={step.route}>
              {nameOf(step.obtains)}
              <span className="block text-sm text-muted-foreground">
                {step.title}
              </span>
            </li>
          ))}
        </ol>
      </details>
      <p className="mt-2 text-sm text-muted-foreground">
        {SOLVER[plan.solver.status].title}. {SOLVER[plan.solver.status].text}
      </p>
      {!current && (
        <Button
          variant="outline"
          className="mt-4 self-start"
          disabled={busy}
          onClick={onUse}
        >
          Switch to this plan
        </Button>
      )}
    </li>
  );
}
