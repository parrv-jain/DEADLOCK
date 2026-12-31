import {
  CalendarDays,
  CircleCheck,
  CirclePause,
  Footprints,
  IndianRupee,
  Route,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";

import { Notice, Panel, Status } from "@/components/ui/basics";
import { Fold } from "@/components/ui/fold";
import type { PlanResponse } from "@/lib/api/schema";
import { count, list, rupees } from "@/lib/format";
import { COVERAGE_GAP, OBJECTIVES, SOLVER } from "@/lib/labels";
import { cn } from "@/lib/utils";
import { goalCounts, isCoverageGap, outcomeOf, planTime } from "@/lib/view";

/** Where the case stands. Every figure comes from the backend, and unknown is never zero. */
export function Overview({ response }: { response: PlanResponse }) {
  const { result, preferences, history, progress } = response;
  const { plan, analysis } = result;
  const outcome = outcomeOf(response);
  const goals = goalCounts(response);
  const estimated = (total: string) =>
    plan?.estimated.includes(total) ? "estimate" : "official values";
  const loops = analysis.cycles.filter((cycle) => cycle.status !== "deadlock");
  const { deadlocks } = analysis;
  const done = result.outcome === "nothing_to_do";
  return (
    <Panel aria-labelledby="overview">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <h2 id="overview" className="text-2xl font-bold">
          {outcome.title}
        </h2>
        <Status tone={outcome.tone}>
          {goals.held + goals.planned} of {goals.total} within reach
        </Status>
      </div>
      <p className="mt-1 max-w-3xl text-muted-foreground">
        {isCoverageGap(response) ? COVERAGE_GAP.text : result.headline}
      </p>

      <Progress {...goals} />

      <div className="mt-5 grid gap-3 xl:grid-cols-2">
        <dl data-figures className="grid grid-cols-3 gap-3">
          {plan ? (
            <>
              <Figure
                icon={CalendarDays}
                title="Time left"
                value={planTime(plan)}
                note={
                  plan.open_ended.length
                    ? "an application has no known end"
                    : estimated("elapsed_days")
                }
              />
              <Figure
                icon={IndianRupee}
                title="Fees left"
                value={rupees(plan.totals.cost_paise)}
                note={estimated("cost_paise")}
              />
              <Figure
                icon={Footprints}
                title="Visits left"
                value={String(plan.totals.visits)}
                note={estimated("visits")}
              />
            </>
          ) : (
            (
              [
                [CalendarDays, "Time left"],
                [IndianRupee, "Fees left"],
                [Footprints, "Visits left"],
              ] as const
            ).map(([icon, title]) => (
              <Figure
                key={title}
                icon={icon}
                title={title}
                value={done ? "None" : "Not known"}
                note={done ? "all done" : "no plan yet"}
                quiet
              />
            ))
          )}
        </dl>
        <dl className="grid grid-cols-3 gap-3">
          <Figure
            icon={CircleCheck}
            title="Recovered"
            value={String(goals.held)}
            note={`of ${count(goals.total, "goal")}`}
          />
          <Figure
            icon={Route}
            title="Recoverable"
            value={String(goals.planned)}
            note="in this plan"
          />
          <Figure
            icon={CirclePause}
            title="On hold"
            value={String(goals.blocked)}
            note={
              deadlocks.length
                ? count(deadlocks.length, "deadlock")
                : goals.blocked
                  ? "reasons below"
                  : "nothing stuck"
            }
          />
        </dl>
      </div>

      <dl className="mt-5 grid gap-x-8 gap-y-3 border-t pt-4 sm:grid-cols-2 xl:grid-cols-3">
        <Fact title="What matters most to you">
          {OBJECTIVES[preferences.objective].title}
        </Fact>
        {plan && (
          <Fact title="Result of the search">
            {SOLVER[plan.solver.status].title}
            <Small>{SOLVER[plan.solver.status].text}</Small>
          </Fact>
        )}
        <Fact title="Checked for you">
          {count(analysis.routes.length, "route")}
          <Small>
            {deadlocks.length + loops.length === 0
              ? "No loop between them."
              : list(
                  [
                    deadlocks.length && count(deadlocks.length, "genuine deadlock"),
                    loops.length &&
                      `${count(loops.length, "loop")} that ${loops.length === 1 ? "is" : "are"} not a deadlock`,
                  ].filter((text) => typeof text === "string"),
                )}
          </Small>
        </Fact>
        {progress.length > 0 && (
          <Fact title="In progress">
            {count(progress.length, "application")}
            <Small>Only what is left of them is in the figures above.</Small>
          </Fact>
        )}
        {history.applications.length > 0 && (
          <Fact title="Already behind you">
            {history.has_unknown_values &&
            !history.paid_paise &&
            !history.visits
              ? count(history.applications.length, "application")
              : `${history.has_unknown_values ? "At least " : ""}${rupees(history.paid_paise)}, ${count(history.visits, "visit")}`}
            <Small>Not part of the figures above.</Small>
          </Fact>
        )}
      </dl>

      {result.problems.length > 0 && (
        <div className="mt-4">
          <Notice tone="blocked" title="The planner reported a problem">
            {result.problems.map((problem) => (
              <p key={problem}>{problem}</p>
            ))}
          </Notice>
        </div>
      )}
      <Fold title="What this plan assumes" className="mt-4">
        <ul className="mt-1 list-disc space-y-1 pl-5 text-muted-foreground">
          {[...result.notices, ...result.assumptions].map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      </Fold>
    </Panel>
  );
}

/** One segment for each goal, in the order recovered, planned, on hold. */
function Progress({
  total,
  held,
  planned,
  blocked,
}: ReturnType<typeof goalCounts>) {
  const parts = [
    ...Array<string>(held).fill("bg-teal"),
    ...Array<string>(planned).fill("border-2 border-teal bg-teal-soft"),
    ...Array<string>(blocked).fill("border-2 border-dashed border-input bg-muted"),
  ];
  return (
    <div className="mt-5">
      <div className="flex gap-1.5" aria-hidden>
        {parts.slice(0, 40).map((look, index) => (
          <span key={index} className={cn("h-3 flex-1 rounded-full", look)} />
        ))}
      </div>
      <p className="mt-2 text-sm">
        <strong>Your goals: </strong>
        {held} recovered, {planned} in the plan, {blocked} on hold
        <span className="sr-only">, {total} altogether</span>
      </p>
    </div>
  );
}

function Figure({
  icon: Icon,
  title,
  value,
  note,
  quiet,
}: {
  icon: LucideIcon;
  title: string;
  value: string;
  note: string;
  /** For something that is not known, which should not look like a result. */
  quiet?: boolean;
}) {
  return (
    <div className="rounded-lg bg-background p-3 sm:p-4">
      <dt className="flex items-center gap-1.5 text-sm font-semibold text-muted-foreground">
        <Icon className="size-4 shrink-0 max-sm:hidden" aria-hidden />
        {title}
      </dt>
      <dd>
        <span
          className={cn(
            "block leading-tight font-bold",
            quiet ? "text-lg text-muted-foreground" : "text-xl sm:text-2xl",
          )}
        >
          {value}
        </span>
        <span className="block text-sm text-muted-foreground">{note}</span>
      </dd>
    </div>
  );
}

function Fact({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm font-semibold text-muted-foreground">{title}</dt>
      <dd className="font-semibold">{children}</dd>
    </div>
  );
}

function Small({ children }: { children: ReactNode }) {
  return (
    <span className="block text-sm font-normal text-muted-foreground">
      {children}
    </span>
  );
}
