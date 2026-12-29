import { Check } from "lucide-react";
import { useState } from "react";

import { PreferencePicker } from "@/components/preference-picker";
import { Notice, Panel, Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import type { Plan, PlanResponse, Preferences } from "@/lib/api/schema";
import { count, list, rupees } from "@/lib/format";
import { OBJECTIVES, SOLVER } from "@/lib/labels";
import { elapsedText, winsOn, type NameOf } from "@/lib/view";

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
          <ul className="mt-4 grid gap-4 lg:grid-cols-2">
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
        <h3 className="text-xl font-bold">{list(best)}</h3>
        {current && (
          <Status tone="good" icon={Check}>
            Your plan
          </Status>
        )}
      </div>
      <dl className="mt-3 grid grid-cols-3 gap-3">
        {[
          ["Time", elapsedText(plan.totals.elapsed_days)],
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
