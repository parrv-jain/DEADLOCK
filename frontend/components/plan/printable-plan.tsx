import type { ReactNode } from "react";

import { ModeBanner } from "@/components/mode-banner";
import { ChecklistSection } from "@/components/plan/checklist";
import { GuidanceCard } from "@/components/plan/guidance";
import { Notice } from "@/components/ui/basics";
import type { PlanResponse } from "@/lib/api/schema";
import { count, date, list, rupees } from "@/lib/format";
import { INCIDENTS, OBJECTIVES, OUTCOMES } from "@/lib/labels";
import type { Session } from "@/lib/session";
import {
  entriesOf,
  itemNames,
  planTime,
  SECTIONS,
  startText,
  type NameOf,
} from "@/lib/view";

/** The whole plan for paper. Contains nothing that could open the saved case. */
export function PrintablePlan({
  session,
  printedAt,
  isCopy,
}: {
  session: Session;
  printedAt: Date;
  /** It could not be compared with what is saved. */
  isCopy: boolean;
}) {
  const { response, incident, scenario, saved } = session;
  const { result, checklist, board, preferences } = response;
  const { plan } = result;
  const nameOf = itemNames(response);
  const outdated = saved && (saved.gone || !saved.check.is_current);
  return (
    <article className="space-y-8 print:space-y-5" data-printable>
      <header className="space-y-4">
        <h1 className="text-3xl font-bold">Recovery plan</h1>
        <p className="text-muted-foreground">
          Made with DEADLOCK. Printed on{" "}
          {printedAt.toLocaleString("en-IN", {
            dateStyle: "long",
            timeStyle: "short",
          })}
          .{incident && ` After: ${INCIDENTS[incident].title.toLowerCase()}.`}
        </p>
        <ModeBanner mode={result.mode} scenario={scenario} />
        {outdated && (
          <Notice tone="blocked" title="This plan is out of date. Do not follow it.">
            Make a new plan in DEADLOCK, and print that one.
          </Notice>
        )}
        {isCopy && !outdated && (
          <Notice tone="pending" title="This may not be the newest version">
            The saved case could not be reached when this was printed.
          </Notice>
        )}
      </header>

      <Part title={plan ? OUTCOMES[result.outcome].title : "This is not a plan"}>
        <p>{result.headline}</p>
        {!plan && result.outcome !== "nothing_to_do" && (
          <p className="mt-1 font-semibold">
            There are no steps to follow yet. Below is what to find out first.
          </p>
        )}
        {plan && (
          <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              ["Time left", planTime(plan)],
              ["Fees left", rupees(plan.totals.cost_paise)],
              ["Visits left", String(plan.totals.visits)],
              ["Planned for", OBJECTIVES[preferences.objective].title],
            ].map(([title, value]) => (
              <div key={title}>
                <dt className="text-sm text-muted-foreground">{title}</dt>
                <dd className="text-lg font-bold">{value}</dd>
              </div>
            ))}
          </dl>
        )}
        {plan && (
          <p className="mt-2 text-sm text-muted-foreground">
            {response.counted_from &&
              `Day 0 is ${date(response.counted_from)}. `}
            {plan.estimated.length > 0 && "Some values are estimates. "}
            Nothing here is a promised date.
          </p>
        )}
        <h3 className="mt-5 font-bold">What you want to recover</h3>
        <ul className="mt-1 list-disc pl-5">
          {result.goals.map((goal) => (
            <li key={goal}>
              {nameOf(goal)}: {goalText(goal, response)}
            </li>
          ))}
        </ul>
      </Part>

      {checklist &&
        SECTIONS.map(({ title, of }) => (
          <ChecklistSection
            key={title}
            title={title}
            entries={entriesOf(checklist.entries, of)}
            response={response}
          />
        ))}

      {checklist && checklist.blocked.length > 0 && (
        <Part title="Blocked: not part of the plan">
          <p>
            No verified way is open for these. What is marked as an unverified
            lead has not been checked by a person. Do not follow it without asking
            the office.
          </p>
          <ul className="mt-3 space-y-4">
            {checklist.blocked.map((guidance) => (
              <GuidanceCard
                key={guidance.item}
                guidance={guidance}
                unlock={
                  board.on_hold.find((hold) => hold.item === guidance.item)
                    ?.unlock_options ?? null
                }
                dataset={result.dataset}
                nameOf={nameOf}
                onPaper
              />
            ))}
          </ul>
        </Part>
      )}
      {!checklist && plan && <PlainSteps response={response} nameOf={nameOf} />}

      <Part title="What this rests on">
        <ul className="list-disc space-y-1 pl-5">
          {[...result.assumptions, ...result.notices].map((text) => (
            <li key={text}>{text}</li>
          ))}
          <li>The rules are those of {date(result.as_of)}.</li>
        </ul>
        <p className="mt-3">
          DEADLOCK gives guidance, not legal advice. Offices make the final
          decision. It is not a government service. Do not write ID numbers on
          this page.
        </p>
      </Part>
    </article>
  );
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title}>
      <h2 className="mb-2 text-2xl font-bold">{title}</h2>
      {children}
    </section>
  );
}

function goalText(goal: string, { result, progress }: PlanResponse): string {
  if (result.goals_already_held.includes(goal)) return "you have it";
  if (result.goals_blocked.includes(goal)) return "blocked, see below";
  const step = result.plan?.steps.find(({ obtains }) => obtains === goal);
  if (!step) return "not planned yet";
  return progress.some(({ obtains }) => obtains === goal)
    ? `in progress, step ${step.number}`
    : `step ${step.number} of ${result.plan!.steps.length}`;
}

/** For a plan from before there were checklists. */
function PlainSteps({
  response,
  nameOf,
}: {
  response: PlanResponse;
  nameOf: NameOf;
}) {
  return (
    <Part title="Steps">
      <ol className="list-decimal space-y-2 pl-6">
        {response.result.plan!.steps.map((step) => (
          <li key={step.route}>
            {nameOf(step.obtains)}: {step.title}, {step.office}. {startText(step)},{" "}
            {rupees(step.fee_paise)}, {count(step.visits, "visit")}. Bring:{" "}
            {list(step.uses.flatMap((use) => use.items).map(nameOf)) || "nothing"}.
          </li>
        ))}
      </ol>
    </Part>
  );
}
