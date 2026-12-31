import { ArrowRight, Building2 } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import type { PlanResponse } from "@/lib/api/schema";
import { count, list } from "@/lib/format";
import { stepMetrics } from "@/lib/rules";
import { expectedText, nextUp, type NameOf } from "@/lib/view";

/** The one thing to look at first, taken from the plan or from what is missing. */
export function NextStep({
  response,
  nameOf,
  busy,
  onShow,
  onAnswer,
}: {
  response: PlanResponse;
  nameOf: NameOf;
  busy: boolean;
  /** Brings the actions into view, at one application if there is a route. */
  onShow: (route?: string) => void;
  onAnswer: () => void;
}) {
  const next = nextUp(response);
  if (!next) return null;
  switch (next.kind) {
    case "step": {
      const { step, others } = next;
      const later = (response.result.plan?.steps ?? [])
        .filter((entry) => entry.number > step.number)
        .slice(0, 3);
      const bring = [...new Set(step.uses.flatMap((use) => use.items))];
      return (
        <Card
          title={step.title}
          action={
            <Go onClick={() => onShow(step.route)}>Go to this step</Go>
          }
        >
          <p className="flex items-start gap-2">
            <Building2 className="mt-1 size-4 shrink-0" aria-hidden />
            {step.office}
          </p>
          <p>
            <strong className="text-white">Bring: </strong>
            {bring.length ? list(bring.map(nameOf)) : "nothing"}
          </p>
          <p>{stepMetrics(step).join(" · ")}</p>
          {others > 0 && (
            <p>
              You can start {count(others, "other step")} right away as well.
            </p>
          )}
          {later.length > 0 && (
            <div className="border-t border-navy-line pt-3">
              <p className="font-semibold text-white">After that</p>
              <ol className="mt-1 space-y-1 text-sm">
                {later.map((entry) => (
                  <li key={entry.route} className="flex gap-2">
                    <span className="font-mono text-mint">{entry.number}</span>
                    {nameOf(entry.obtains)}
                  </li>
                ))}
              </ol>
            </div>
          )}
        </Card>
      );
    }
    case "wait":
      return (
        <Card
          title={`Wait for your ${nameOf(next.progress.obtains)}`}
          action={
            <Go onClick={() => onShow(next.progress.route)}>
              Go to this application
            </Go>
          }
        >
          <p>{expectedText(next.progress)}</p>
          <p>Say so here when it arrives, or when you hear anything new.</p>
        </Card>
      );
    case "question":
      return (
        <Card
          title="Answer what is still open"
          action={
            <Go disabled={busy} onClick={onAnswer}>
              Answer the questions
            </Go>
          }
        >
          <p>
            {next.facts.length
              ? `${count(next.facts.length, "answer")} may open a way: ${list(next.facts.slice(0, 3).map(nameOf), "and")}${next.facts.length > 3 ? " and more" : ""}`
              : "An answer decides which routes apply to you."}
          </p>
        </Card>
      );
    case "unlock":
      return (
        <Card
          title={`Look for: ${list(next.items.map(nameOf))}`}
          action={<Go onClick={() => onShow()}>See what would help</Go>}
        >
          <p>
            Having that would open a way to your {nameOf(next.goal)}. Other
            things that would help are listed below, if there are any.
          </p>
        </Card>
      );
    case "gap":
      return (
        <Card
          title="Check the official pages first"
          action={<Go onClick={() => onShow()}>See what we found</Go>}
        >
          <p>
            {next.leads
              ? `We found ${count(next.leads, "way")} on official pages, but nobody has confirmed ${next.leads === 1 ? "it" : "them"}. Ask the office before you go or pay.`
              : "We have no information about these documents. Ask the office that issued them."}
          </p>
        </Card>
      );
    case "done":
      return (
        <Card title="You have everything you asked for">
          <p>Need something else? Change what you need below.</p>
        </Card>
      );
  }
}

function Card({
  title,
  action,
  children,
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section
      aria-labelledby="next-step"
      className="on-navy flex flex-col rounded-xl bg-navy p-5 text-navy-muted shadow-lift sm:p-6"
    >
      <p className="font-semibold text-mint">Recommended next step</p>
      <h2 id="next-step" className="mt-1 text-2xl font-bold text-white">
        {title}
      </h2>
      <div className="mt-3 flex-1 space-y-2">{children}</div>
      {action && <div className="mt-5">{action}</div>}
    </section>
  );
}

function Go({
  children,
  ...props
}: {
  children: ReactNode;
  disabled?: boolean;
  onClick: () => void;
}) {
  return (
    <Button variant="mint" className="w-full" {...props}>
      {children}
      <ArrowRight aria-hidden />
    </Button>
  );
}
