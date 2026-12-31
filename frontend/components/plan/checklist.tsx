import { Building2 } from "lucide-react";

import { StepActions } from "@/components/plan/action-card";
import { GuidanceCard, NextSteps } from "@/components/plan/guidance";
import { pastFacts } from "@/components/plan/history";
import { ApplyLink, OfficialLinks } from "@/components/plan/official-links";
import { PreparationList } from "@/components/plan/preparation";
import { RunningActions, RunningFacts } from "@/components/plan/running-card";
import { Notice, Panel, Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Fold } from "@/components/ui/fold";
import type { OnAction } from "@/lib/actions";
import type {
  ChecklistEntry,
  PastApplicationSummary,
  PlanResponse,
  PlanStep,
  ProgressSummary,
} from "@/lib/api/schema";
import { list, question } from "@/lib/format";
import { ACTIONS, APPLY_BY, RULE_STATUS } from "@/lib/labels";
import { stepMetrics } from "@/lib/rules";
import { endText, entriesOf, SECTIONS, startText, type NameOf } from "@/lib/view";

/** Where every application stands and what it needs, as the backend worked it out. */
export function ChecklistView({
  response,
  nameOf,
  busy,
  onAction,
  onAnswer,
  onPlanAgain,
}: {
  response: PlanResponse;
  nameOf: NameOf;
  busy: boolean;
  onAction: OnAction;
  onAnswer: () => void;
  onPlanAgain: () => void;
}) {
  const { checklist, result, board } = response;
  if (!checklist) {
    return (
      <Notice
        tone="pending"
        title="This plan has no checklist yet"
        action={
          <Button disabled={busy} onClick={onPlanAgain}>
            Make a new plan
          </Button>
        }
      >
        It was made with an earlier version of DEADLOCK. Your answers and your
        progress stay as they are.
      </Notice>
    );
  }
  const { entries, blocked } = checklist;
  if (!entries.length && !blocked.length) {
    return (
      <Notice tone="good" title="There is nothing left to do">
        You have every document you asked for.
      </Notice>
    );
  }
  // Several goals often wait for the same reason. Then it is said once, above them.
  const reason = ({ explanation, next_steps }: (typeof blocked)[number]) =>
    [explanation, ...next_steps].join("\n");
  const shared = blocked.length > 1 && new Set(blocked.map(reason)).size === 1;
  return (
    <div className="space-y-10">
      {SECTIONS.map(({ title, of }) => (
        <ChecklistSection
          key={title}
          title={title}
          entries={entriesOf(entries, of)}
          response={response}
          actions={{ busy, onAction }}
        />
      ))}
      {blocked.length > 0 && (
        <section aria-label="Blocked">
          <h2 className="text-2xl font-bold">Blocked</h2>
          <p className="text-muted-foreground">
            Not part of your plan. This says why, and what to find out.
          </p>
          {shared && (
            <Panel className="mt-3" data-shared-reason>
              <p className="font-bold">
                The same applies to all {blocked.length} goals below
              </p>
              <p className="mt-1">{blocked[0].explanation}</p>
              <NextSteps steps={blocked[0].next_steps} />
            </Panel>
          )}
          <ul className="mt-3 space-y-4">
            {blocked.map((guidance) => (
              <GuidanceCard
                key={guidance.item}
                guidance={guidance}
                reasonAbove={shared}
                unlock={
                  board.on_hold.find((hold) => hold.item === guidance.item)
                    ?.unlock_options ?? null
                }
                dataset={result.dataset}
                nameOf={nameOf}
                busy={busy}
                onAnswer={onAnswer}
                onPlanAgain={onPlanAgain}
              />
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

type Actions = { busy: boolean; onAction: OnAction };

/** One status. Without `actions` it is meant for paper, with everything written out. */
export function ChecklistSection({
  title,
  entries,
  response,
  actions,
}: {
  title: string;
  entries: ChecklistEntry[];
  response: PlanResponse;
  actions?: Actions;
}) {
  if (!entries.length) return null;
  const steps = new Map(
    response.result.plan?.steps.map((step) => [step.route, step]),
  );
  return (
    <section aria-label={title} data-section={title}>
      <h2 className="text-2xl font-bold">
        {title}{" "}
        <span className="font-normal text-muted-foreground">
          ({entries.length})
        </span>
      </h2>
      <ul className="mt-3 space-y-4">
        {entries.map((entry, index) => (
          <Entry
            key={`${entry.route}${index}`}
            entry={entry}
            step={entry.step === null ? undefined : steps.get(entry.route)}
            progress={
              entry.status === "in_progress"
                ? response.progress.find(({ route }) => route === entry.route)
                : undefined
            }
            past={pastOf(entry, response)}
            response={response}
            actions={actions}
          />
        ))}
      </ul>
    </section>
  );
}

/** Finished work is listed in the order of the history, also if a route was used twice. */
function pastOf(
  entry: ChecklistEntry,
  { checklist, history }: PlanResponse,
): PastApplicationSummary | undefined {
  const finished = entriesOf(checklist?.entries ?? [], [
    "completed",
    "refused",
    "stopped",
  ]);
  return history.applications[finished.indexOf(entry)];
}

function Entry({
  entry,
  step,
  progress,
  past,
  response,
  actions,
}: {
  entry: ChecklistEntry;
  step?: PlanStep;
  progress?: ProgressSummary;
  past?: PastApplicationSummary;
  response: PlanResponse;
  actions?: Actions;
}) {
  const { dataset, analysis } = response.result;
  const { status, route, title, preparation } = entry;
  const onPaper = !actions;
  const ruleStatus = analysis.routes.find(({ id }) => id === route)?.rule_status;
  const notes = [...(step?.limitations ?? []), ...entry.to_confirm];
  return (
    <li
      data-route={route}
      data-status={status}
      className="rounded-xl border bg-card p-4 shadow-card sm:p-5 print:break-inside-avoid"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="text-xl font-bold">
          {entry.step !== null && (
            <span className="font-mono text-teal">
              <span className="sr-only">Step </span>
              {entry.step}{" "}
            </span>
          )}
          {entry.item_name}
        </h3>
        <Status tone={ACTIONS[status].tone}>{ACTIONS[status].title}</Status>
      </div>
      <p className="mt-1 text-lg">{title}</p>
      <p className="mt-1 flex items-start gap-2 text-muted-foreground">
        <Building2 className="mt-1 size-4 shrink-0" aria-hidden />
        <span>
          {entry.office}
          {entry.apply_by.length > 0 &&
            `. Apply ${list(entry.apply_by.map((way) => APPLY_BY[way]), "or")}`}
        </span>
      </p>
      {past ? (
        <p className="mt-2 text-muted-foreground">{pastFacts(past)}</p>
      ) : (
        <p className="mt-2 text-sm">{ACTIONS[status].text}</p>
      )}
      {step && !progress && (
        <p className="mt-2 text-muted-foreground">
          {startText(step)}
          {step.is_immediate ? ", " : " "}
          {endText(step)}: {stepMetrics(step).join(" · ")} ·{" "}
          {dataset === "synthetic"
            ? "Fictional rule"
            : ruleStatus && RULE_STATUS[ruleStatus]}
        </p>
      )}
      {progress && <RunningFacts progress={progress} />}

      {preparation && (
        <Fold
          title={status === "in_progress" ? "What it needed" : "What to prepare"}
          open={status === "ready"}
          expanded={onPaper}
        >
          <PreparationList preparation={preparation} />
        </Fold>
      )}
      {step && step.instructions.length > 0 && !progress && (
        <ul className="mt-3 list-disc pl-5">
          {step.instructions.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      )}
      {notes.length > 0 && (
        <Fold title={`Confirm before you go (${notes.length})`} expanded={onPaper}>
          <ul className="mt-1 list-disc pl-5">
            {notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </Fold>
      )}
      {entry.links.length > 0 && !past && (
        <Fold title={`Official pages (${entry.links.length})`} expanded={onPaper}>
          <OfficialLinks links={entry.links} dataset={dataset} onPaper={onPaper} />
        </Fold>
      )}
      {entry.other_routes.length > 0 && (
        <Fold
          title={`Other ways to get it (${entry.other_routes.length})`}
          expanded={onPaper}
        >
          <ul className="mt-1 space-y-2">
            {entry.other_routes.map((other) => (
              <li key={other.route}>
                <span className="font-semibold">{other.title}</span>, {other.office}
                <span className="block text-sm text-muted-foreground">
                  {other.why_not
                    ? question(other.why_not)
                    : "Works for you as well. The plan uses the other way, because it suits what matters most to you."}
                </span>
              </li>
            ))}
          </ul>
        </Fold>
      )}

      {actions &&
        (progress ? (
          <RunningActions
            route={route}
            title={title}
            obtained={entry.item_name}
            {...actions}
          />
        ) : (
          step && (
            <StepActions
              step={step}
              obtained={entry.item_name}
              link={
                status === "ready" && (
                  <ApplyLink links={entry.links} dataset={dataset} />
                )
              }
              {...actions}
            />
          )
        ))}
    </li>
  );
}
