import type { ReactNode } from "react";

import { ActionCard } from "@/components/plan/action-card";
import { ApplyLink } from "@/components/plan/official-links";
import { OnHold } from "@/components/plan/on-hold";
import { RunningCard } from "@/components/plan/running-card";
import { Notice } from "@/components/ui/basics";
import type { OnAction } from "@/lib/actions";
import type { PlanResponse, RuleInfo } from "@/lib/api/schema";
import { stepNumbers, type NameOf } from "@/lib/view";

/** Do Now, In Progress, Do Next and On Hold, as sorted by the backend. */
export function Board({
  response,
  rules,
  nameOf,
  busy,
  onAction,
  onHave,
  onAnswer,
}: {
  response: PlanResponse;
  rules: RuleInfo[];
  nameOf: NameOf;
  busy: boolean;
  onAction: OnAction;
  onHave: (item: string) => void;
  onAnswer: () => void;
}) {
  const { board, result, progress, checklist } = response;
  const steps = new Map(result.plan?.steps.map((step) => [step.route, step]));
  const cards = (routes: string[]) =>
    routes.flatMap((route) => {
      const step = steps.get(route);
      return step ? (
        <ActionCard
          key={route}
          step={step}
          waitsFor={
            step.after.length ? stepNumbers(step.after, result.plan!) : null
          }
          nameOf={nameOf}
          fictional={result.dataset === "synthetic"}
          busy={busy}
          link={
            <ApplyLink
              links={
                checklist?.entries.find((entry) => entry.route === route)
                  ?.links ?? []
              }
              dataset={result.dataset}
            />
          }
          onAction={onAction}
        />
      ) : (
        []
      );
    });
  const nothing =
    !board.do_now.length &&
    !board.do_next.length &&
    !board.on_hold.length &&
    !progress.length;
  if (nothing) {
    return result.outcome === "nothing_to_do" ? (
      <Notice tone="good" title="There is nothing left to do">
        You have every document you asked for.
      </Notice>
    ) : (
      <Notice tone="pending" title="There are no steps to show">
        {result.headline} This does not mean that recovery is impossible.
      </Notice>
    );
  }
  return (
    <div className="space-y-10">
      {board.do_now.length > 0 && (
        <Lane title="Do now" text="You have everything these need.">
          {cards(board.do_now)}
        </Lane>
      )}
      {progress.length > 0 && (
        <Lane
          title="In progress"
          text="You have applied. The documents are not here yet, so nothing can use them."
        >
          {progress.map((running) => (
            <RunningCard
              key={running.route}
              progress={running}
              step={steps.get(running.route)}
              nameOf={nameOf}
              busy={busy}
              onAction={onAction}
            />
          ))}
        </Lane>
      )}
      {board.do_next.length > 0 && (
        <Lane title="Do next" text="These wait for an earlier step.">
          {cards(board.do_next)}
        </Lane>
      )}
      {board.on_hold.length > 0 && (
        <section aria-label="On hold" data-lane="on-hold" tabIndex={-1} className="scroll-mt-24 outline-none">
          <LaneTitle
            title="On hold"
            text="No way forward yet, and why."
            size={board.on_hold.length}
          />
          <OnHold
            response={response}
            rules={rules}
            nameOf={nameOf}
            busy={busy}
            onHave={onHave}
            onAnswer={onAnswer}
          />
        </section>
      )}
    </div>
  );
}

function Lane({
  title,
  text,
  children,
}: {
  title: string;
  text: string;
  children: ReactNode[];
}) {
  return (
    <section aria-label={title}>
      <LaneTitle title={title} text={text} size={children.length} />
      <ul className="mt-3 space-y-4">{children}</ul>
    </section>
  );
}

function LaneTitle({
  title,
  text,
  size,
}: {
  title: string;
  text: string;
  size: number;
}) {
  return (
    <>
      <h2 className="flex items-center gap-2 text-2xl font-bold">
        {title}
        <span
          aria-hidden
          className="grid h-7 min-w-7 place-items-center rounded-full bg-muted px-2 text-base"
        >
          {size}
        </span>
      </h2>
      <p className="text-muted-foreground">{text}</p>
    </>
  );
}
