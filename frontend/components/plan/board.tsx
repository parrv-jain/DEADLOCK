import type { ReactNode } from "react";

import { ActionCard, type StepAction } from "@/components/plan/action-card";
import { DeadlockNotice, OnHoldCard } from "@/components/plan/on-hold";
import { Notice } from "@/components/ui/basics";
import type { PlanResponse, PlanStep, RuleInfo } from "@/lib/api/schema";
import { stepNumbers, type NameOf } from "@/lib/view";

/** Do Now, Do Next and On Hold, as sorted by the backend. */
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
  onAction: (action: StepAction, step: PlanStep) => void;
  onHave: (item: string) => void;
  onAnswer: () => void;
}) {
  const { board, result } = response;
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
          onAction={onAction}
        />
      ) : (
        []
      );
    });
  const nothing =
    !board.do_now.length && !board.do_next.length && !board.on_hold.length;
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
      {board.do_next.length > 0 && (
        <Lane title="Do next" text="These wait for an earlier step.">
          {cards(board.do_next)}
        </Lane>
      )}
      {board.on_hold.length > 0 && (
        <Lane
          title="On hold"
          text="No way forward yet, and why."
          before={result.analysis.deadlocks.map((deadlock) => (
            <DeadlockNotice
              key={deadlock.id}
              deadlock={deadlock}
              nameOf={nameOf}
            />
          ))}
        >
          {board.on_hold.map((hold) => (
            <OnHoldCard
              key={hold.item}
              hold={hold}
              response={response}
              rules={rules}
              nameOf={nameOf}
              busy={busy}
              onHave={onHave}
              onAnswer={onAnswer}
            />
          ))}
        </Lane>
      )}
    </div>
  );
}

function Lane({
  title,
  text,
  before,
  children,
}: {
  title: string;
  text: string;
  before?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section aria-label={title}>
      <h2 className="text-2xl font-bold">{title}</h2>
      <p className="text-muted-foreground">{text}</p>
      {before}
      <ul className="mt-3 space-y-4">{children}</ul>
    </section>
  );
}
