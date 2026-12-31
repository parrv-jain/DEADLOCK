import {
  CircleHelp,
  CircleSlash,
  FileSearch,
  KeyRound,
  LockKeyhole,
  Repeat,
  type LucideIcon,
} from "lucide-react";
import { Fragment, type ReactNode } from "react";

import { NextSteps } from "@/components/plan/guidance";
import { LeadCard } from "@/components/plan/lead-card";
import { IconTile, Status, type TileTone } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Fold } from "@/components/ui/fold";
import type {
  BlockReason,
  DeadlockResult,
  OnHoldItem,
  PlanResponse,
  RouteResult,
  RuleInfo,
} from "@/lib/api/schema";
import { count, list } from "@/lib/format";
import { COVERAGE_GAP, EXCLUSIONS, REASONS } from "@/lib/labels";
import { isCoverageGap, type NameOf } from "@/lib/view";

type Group = {
  title: string;
  text: string;
  icon: LucideIcon;
  tone: TileTone;
  of: BlockReason[];
};

/** Different problems need different answers, so each kind stands on its own. */
const GROUPS: Group[] = [
  {
    title: "Locked in a loop",
    text: REASONS.circular.text,
    icon: LockKeyhole,
    tone: "red",
    of: ["circular"],
  },
  {
    title: "Waiting for your answer",
    text: "An open question never counts as a yes. Answering it may open a way.",
    icon: CircleHelp,
    tone: "amber",
    of: ["eligibility_unknown"],
  },
  {
    title: "Something is in the way",
    text: "This is not a deadlock. One more document, or another way, can be enough.",
    icon: CircleSlash,
    tone: "red",
    of: ["missing_prerequisite", "route_refused", "not_eligible"],
  },
  {
    title: COVERAGE_GAP.title,
    text: COVERAGE_GAP.text,
    icon: FileSearch,
    tone: "plum",
    of: ["no_verified_route", "no_known_route"],
  },
];
const COVERAGE = GROUPS[3];

type HoldProps = {
  response: PlanResponse;
  rules: RuleInfo[];
  nameOf: NameOf;
  busy: boolean;
  onHave: (item: string) => void;
  onAnswer: () => void;
};

/** Every goal without a way forward, sorted by the backend's reason. */
export function OnHold(props: HoldProps) {
  const { board, result, checklist } = props.response;
  const stepsFor = (item: string) =>
    checklist?.blocked.find((entry) => entry.item === item)?.next_steps ?? [];
  return (
    <div className="mt-4 space-y-8">
      {GROUPS.map((group) => {
        const holds = board.on_hold.filter((hold) =>
          group.of.includes(hold.reason),
        );
        if (!holds.length) return null;
        const isCoverage = group === COVERAGE;
        // Said once above the documents instead of once for each of them.
        const shared = isCoverage
          ? stepsFor(holds[0].item).filter((step) =>
              holds.every((hold) => stepsFor(hold.item).includes(step)),
            )
          : [];
        return (
          <section key={group.title} aria-label={group.title}>
            <div className="flex items-center gap-3">
              <IconTile icon={group.icon} tone={group.tone} />
              <div className="min-w-0">
                <h3 className="text-xl font-bold">{group.title}</h3>
                {/* The overview has just said the same if there is no other problem. */}
                {!(isCoverage && isCoverageGap(props.response)) && (
                  <p className="max-w-3xl text-muted-foreground">
                    {group.text}
                  </p>
                )}
              </div>
            </div>
            {group.of.includes("circular") &&
              result.analysis.deadlocks.map((deadlock) => (
                <DeadlockNotice
                  key={deadlock.id}
                  deadlock={deadlock}
                  nameOf={props.nameOf}
                />
              ))}
            {isCoverage && (
              <div className="mt-3 rounded-lg border border-plum/30 bg-plum-soft px-4 py-3">
                <p>
                  <strong className="text-plum">
                    {result.mode === "demo"
                      ? "Unverified leads (fictional)."
                      : "Unverified leads."}
                  </strong>{" "}
                  Nobody has confirmed these. Ask the office before you rely on
                  them.
                </p>
                <NextSteps steps={shared} />
              </div>
            )}
            <ul className="mt-3 space-y-4">
              {holds.map((hold) => {
                const steps = stepsFor(hold.item).filter(
                  (step) => !shared.includes(step),
                );
                return isCoverage ? (
                  <GapCard
                    key={hold.item}
                    hold={hold}
                    nextSteps={steps}
                    {...props}
                  />
                ) : (
                  <OnHoldCard
                    key={hold.item}
                    hold={hold}
                    nextSteps={steps}
                    {...props}
                  />
                );
              })}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

/** One loop, drawn and explained once, above the goals that it holds up. */
function DeadlockNotice({
  deadlock,
  nameOf,
}: {
  deadlock: DeadlockResult;
  nameOf: NameOf;
}) {
  // One closed walk through the loop, as the backend found it.
  const walk = deadlock.example.length > 1 ? deadlock.example : deadlock.items;
  return (
    <div className="mt-3 rounded-xl border-2 border-red bg-red-soft p-4 sm:p-5">
      <p className="flex items-start gap-2 text-lg font-bold text-red">
        <Repeat className="mt-1 size-5 shrink-0" aria-hidden />
        <span>
          Stuck in the same loop: {list(deadlock.items.map(nameOf))}
        </span>
      </p>
      <p
        className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-2"
        aria-hidden
      >
        {[...walk, ...(walk[0] === walk.at(-1) ? [] : [walk[0]])].map(
          (item, index) => (
            <Fragment key={index}>
              {index > 0 && <span className="text-sm text-red">needs</span>}
              <span className="rounded-lg border border-red bg-card px-3 py-1 font-semibold">
                {nameOf(item)}
              </span>
            </Fragment>
          ),
        )}
      </p>
      <p className="mt-3">{deadlock.explanation}</p>
    </div>
  );
}

/** Blocked goals with the backend's reasons. Only `circular` is called a deadlock. */
function OnHoldCard({
  hold,
  nextSteps,
  response,
  nameOf,
  busy,
  onHave,
  onAnswer,
}: HoldProps & { hold: OnHoldItem; nextSteps: string[] }) {
  const { analysis } = response.result;
  const reason = REASONS[hold.reason];
  const circular = hold.reason === "circular";
  const unknown = hold.reason === "eligibility_unknown";
  const inside = analysis.deadlocks.some((d) => d.items.includes(hold.item));
  const item = analysis.items.find((entry) => entry.id === hold.item);
  const routes = analysis.routes.filter((route) => route.obtains === hold.item);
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
    <HoldFrame
      name={hold.name}
      className={inside ? "border-2 border-red" : ""}
      status={
        <Status
          tone={inside ? "deadlock" : unknown ? "pending" : "blocked"}
          icon={circular ? LockKeyhole : unknown ? CircleHelp : CircleSlash}
        >
          {circular && !inside ? "Waiting for a deadlock" : reason.title}
        </Status>
      }
    >
      <p className="mt-2">{hold.explanation}</p>
      {causes.length > 0 && (
        <p className="mt-3">
          <strong>Held up by: </strong>
          {list(causes.map(nameOf))}
        </p>
      )}

      {sets.length > 0 && (
        <div className="mt-4 rounded-lg border border-teal/40 bg-teal-soft p-4">
          <p className="flex items-center gap-2 font-bold text-teal">
            <KeyRound className="size-5 shrink-0" aria-hidden />
            {sets.length === 1 ? "This would help" : "Any one of these would help"}
          </p>
          <p className="text-sm">
            The smallest additions that would open a way.
          </p>
          <ul className="mt-3 divide-y rounded-lg border bg-card">
            {sets.map((set) => (
              <li
                key={set.join()}
                className="flex flex-wrap items-center justify-between gap-2 px-3 py-2"
              >
                <span className="font-semibold">{list(set.map(nameOf))}</span>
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
            <p className="mt-2 text-sm">
              The search for ways out is limited in size. There may be others.
            </p>
          )}
        </div>
      )}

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

      <NextSteps steps={nextSteps} />
      {routes.length > 0 && (
        <Fold title={`Routes we checked (${routes.length})`}>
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
        </Fold>
      )}
    </HoldFrame>
  );
}

/** A document that our own data does not cover. Shows the leads instead of a failure. */
function GapCard({
  hold,
  nextSteps,
  response,
  rules,
  nameOf,
}: HoldProps & { hold: OnHoldItem; nextSteps: string[] }) {
  const { result } = response;
  const leads = rules.filter((rule) => hold.unverified_leads.includes(rule.id));
  const others = hold.unverified_leads.length - leads.length;
  return (
    <HoldFrame
      name={hold.name}
      status={
        <Status tone="pending" icon={CircleHelp}>
          {REASONS[hold.reason].title}
        </Status>
      }
    >
      {hold.unverified_leads.length === 0 && (
        <p className="mt-2">{hold.explanation}</p>
      )}
      <NextSteps steps={nextSteps} />
      {leads.length > 0 && (
        <ul className="mt-3 grid gap-3">
          {leads.map((rule) => (
            <LeadCard
              key={rule.id}
              rule={rule}
              held={result.held}
              dataset={result.dataset}
              nameOf={nameOf}
            />
          ))}
        </ul>
      )}
      {others > 0 && (
        <p className="mt-2 text-muted-foreground">
          {count(others, "lead")} could not be shown. Load the page again.
        </p>
      )}
    </HoldFrame>
  );
}

function HoldFrame({
  name,
  status,
  className = "",
  children,
}: {
  name: string;
  status: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <li
      className={`rounded-xl border bg-card p-4 shadow-card sm:p-5 ${className}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h4 className="text-xl font-bold">{name}</h4>
        {status}
      </div>
      {children}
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
