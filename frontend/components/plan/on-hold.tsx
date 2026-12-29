import { CircleHelp, CircleSlash, LockKeyhole, Repeat } from "lucide-react";

import { NextSteps } from "@/components/plan/guidance";
import { RuleDetails } from "@/components/rules/rule-details";
import { Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import type {
  BlockReason,
  DeadlockResult,
  OnHoldItem,
  PlanResponse,
  RouteResult,
  RuleInfo,
} from "@/lib/api/schema";
import { list } from "@/lib/format";
import { EXCLUSIONS, REASONS } from "@/lib/labels";
import type { NameOf } from "@/lib/view";

/** Not blocked for good: an answer or a verified rule may be all that is missing. */
const OPEN_ENDED: Partial<Record<BlockReason, true>> = {
  eligibility_unknown: true,
  no_verified_route: true,
  no_known_route: true,
};

/** One loop, explained once, above the goals that it holds up. */
export function DeadlockNotice({
  deadlock,
  nameOf,
}: {
  deadlock: DeadlockResult;
  nameOf: NameOf;
}) {
  return (
    <div className="mt-3 rounded-lg bg-red-soft p-4">
      <p className="flex items-start gap-2 font-bold text-red">
        <Repeat className="mt-0.5 size-5 shrink-0" aria-hidden />
        <span>
          Stuck in the same loop: {list(deadlock.items.map(nameOf))}
        </span>
      </p>
      <p className="mt-1">{deadlock.explanation}</p>
      <p className="mt-1 text-sm">{REASONS.circular.text}</p>
    </div>
  );
}

/** Blocked goals with the backend's reasons. Only `circular` is called a deadlock. */
export function OnHoldCard({
  hold,
  nextSteps,
  response,
  rules,
  nameOf,
  busy,
  onHave,
  onAnswer,
}: {
  hold: OnHoldItem;
  nextSteps: string[];
  response: PlanResponse;
  rules: RuleInfo[];
  nameOf: NameOf;
  busy: boolean;
  onHave: (item: string) => void;
  onAnswer: () => void;
}) {
  const { analysis, mode } = response.result;
  const reason = REASONS[hold.reason];
  const circular = hold.reason === "circular";
  const inside = analysis.deadlocks.some((d) => d.items.includes(hold.item));
  const item = analysis.items.find((entry) => entry.id === hold.item);
  const routes = analysis.routes.filter((route) => route.obtains === hold.item);
  const leads = rules.filter((rule) => hold.unverified_leads.includes(rule.id));
  const open = [
    ...new Map(
      routes
        .flatMap((route) => route.conditions)
        .filter((condition) => condition.answer === "unknown")
        .map((condition) => [condition.fact, condition]),
    ).values(),
  ];
  const causes = (item?.root_causes ?? []).filter((id) => id !== hold.item);
  const sets = hold.unlock_options?.sets ?? [];
  return (
    <li
      className={`rounded-xl border bg-card p-4 shadow-card sm:p-5 ${inside ? "border-2 border-red" : ""}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="text-xl font-bold">{hold.name}</h3>
        <Status
          tone={inside ? "deadlock" : OPEN_ENDED[hold.reason] ? "pending" : "blocked"}
          icon={
            circular
              ? LockKeyhole
              : OPEN_ENDED[hold.reason]
                ? CircleHelp
                : CircleSlash
          }
        >
          {circular && !inside ? "Waiting for a deadlock" : reason.title}
        </Status>
      </div>
      <p className="mt-2">{hold.explanation}</p>
      {hold.reason === "missing_prerequisite" && (
        <p className="mt-1 text-sm text-muted-foreground">{reason.text}</p>
      )}

      {causes.length > 0 && (
        <p className="mt-3">
          <strong>Held up by: </strong>
          {list(causes.map(nameOf))}
        </p>
      )}

      <NextSteps steps={nextSteps} />

      {open.length > 0 && (
        <div className="mt-4">
          <p className="font-bold">Questions to answer</p>
          <ul className="list-disc pl-5">
            {open.map((condition) => (
              <li key={condition.fact}>{nameOf(condition.fact)}</li>
            ))}
          </ul>
          <Button className="mt-2" size="sm" onClick={onAnswer} disabled={busy}>
            Answer now
          </Button>
        </div>
      )}

      {sets.length > 0 && (
        <div className="mt-4">
          <p className="font-bold">
            {sets.length === 1 ? "This would help" : "Any one of these would help"}
          </p>
          <ul className="mt-2 divide-y rounded-lg border">
            {sets.map((set) => (
              <li
                key={set.join()}
                className="flex flex-wrap items-center justify-between gap-2 px-3 py-2"
              >
                <span>{list(set.map(nameOf))}</span>
                {set.length === 1 && (
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={busy}
                    onClick={() => onHave(set[0])}
                    aria-label={`I have this: ${nameOf(set[0])}`}
                  >
                    I have this
                  </Button>
                )}
              </li>
            ))}
          </ul>
          {hold.unlock_options?.complete === false && (
            <p className="mt-1 text-sm text-muted-foreground">
              The search for ways out is limited in size. There may be others.
            </p>
          )}
        </div>
      )}

      {routes.length > 0 && (
        <details className="mt-4">
          <summary className="min-h-8 cursor-pointer font-semibold text-teal">
            Routes we checked ({routes.length})
          </summary>
          <ul className="mt-1 divide-y">
            {routes.map((route) => (
              <li key={route.id} className="py-2">
                <span className="font-semibold">{route.title}</span>
                <span className="block text-muted-foreground">
                  {routeText(route, nameOf)}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}

      {leads.length > 0 && (
        <div className="mt-4 rounded-lg border border-plum/30 bg-plum-soft p-4">
          <p className="font-bold text-plum">
            {mode === "demo" ? "Unverified leads (fictional)" : "Unverified leads"}
          </p>
          <p>Nobody has confirmed these. Ask the office before you rely on them.</p>
          {leads.map((rule) => (
            <details key={rule.id} className="mt-2 rounded-lg bg-card p-3">
              <summary className="cursor-pointer font-semibold">
                {rule.title}
              </summary>
              <div className="mt-3">
                <RuleDetails rule={rule} nameOf={nameOf} />
              </div>
            </details>
          ))}
        </div>
      )}
    </li>
  );
}

export function routeText(route: RouteResult, nameOf: NameOf): string {
  if (route.excluded_because) return EXCLUSIONS[route.excluded_because];
  if (route.status === "in_progress") return "You have applied. No result yet";
  if (route.status === "other_in_progress") {
    return "Another application for the same document is in progress";
  }
  if (route.status === "needs_own_result") {
    return "Asks for the very document it would give you";
  }
  if (route.missing.length) {
    return `Accepts, but you cannot get yet: ${list(route.missing.map(nameOf), "or")}`;
  }
  return route.status === "blocked" ? "Blocked" : "Possible";
}
