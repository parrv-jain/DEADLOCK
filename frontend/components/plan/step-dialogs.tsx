"use client";

import { useId, useState } from "react";

import type { StepAction } from "@/components/plan/action-card";
import { Sources } from "@/components/rules/sources";
import { Problem, Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import type { ApiProblem } from "@/lib/api/client";
import type { PlanResponse, PlanStep } from "@/lib/api/schema";
import { date, list, parseCount, parseRupees, question } from "@/lib/format";
import { ANSWERS } from "@/lib/labels";
import type { ReplanEvent } from "@/lib/session";
import type { NameOf } from "@/lib/view";

export type OpenStep = { action: StepAction; step: PlanStep };

export function StepDialog({
  open,
  response,
  nameOf,
  pending,
  problem,
  onSend,
  onClose,
}: {
  open: OpenStep;
  response: PlanResponse;
  nameOf: NameOf;
  pending: boolean;
  problem: ApiProblem | null;
  onSend: (event: ReplanEvent, label: string) => void;
  onClose: () => void;
}) {
  const { action, step } = open;
  const obtained = nameOf(step.obtains);
  if (action === "requirements") {
    return (
      <Dialog open onClose={onClose} title="What you need" description={step.title}>
        <StepRequirements step={step} response={response} nameOf={nameOf} />
      </Dialog>
    );
  }
  if (action === "source") {
    return (
      <Dialog open onClose={onClose} title="Where this rule comes from" description={step.title}>
        <Sources sources={step.sources} dataset={response.result.dataset} />
        <p className="mt-4 text-sm text-muted-foreground">
          Plan made with the rules as of {date(response.result.as_of)}.
        </p>
      </Dialog>
    );
  }
  const refused = action === "refused";
  return (
    <Dialog
      open
      onClose={onClose}
      title={refused ? "The office refused" : `You have your ${obtained}`}
      description={
        refused
          ? `“${step.title}” will not be suggested again, and you get a new plan for what is left.`
          : "This step is done. The plan is updated for what is left."
      }
    >
      <WorkForm
        submit={refused ? "Refused, plan again" : "Recovered, update my plan"}
        pending={pending}
        problem={problem}
        note={
          refused
            ? "Leave empty what you do not know."
            : "Leave a field empty to use the value from the rule."
        }
        onSubmit={(work) =>
          onSend(
            refused
              ? { type: "route_refused", route: step.route, ...work }
              : {
                  type: "item_recovered",
                  item: step.obtains,
                  route: step.route,
                  ...work,
                },
            refused ? `Refused: ${step.title}` : `Recovered: ${obtained}`,
          )
        }
      />
    </Dialog>
  );
}

type Work = {
  paid_paise: number | null;
  visits: number | null;
  days: number | null;
};

function WorkForm({
  submit,
  note,
  pending,
  problem,
  onSubmit,
}: {
  submit: string;
  note: string;
  pending: boolean;
  problem: ApiProblem | null;
  onSubmit: (work: Work) => void;
}) {
  const [paid, setPaid] = useState("");
  const [visits, setVisits] = useState("");
  const [days, setDays] = useState("");
  const work: Work = {
    paid_paise: parseRupees(paid),
    visits: parseCount(visits),
    days: parseCount(days),
  };
  const invalid =
    (paid.trim() !== "" && work.paid_paise === null) ||
    (visits.trim() !== "" && work.visits === null) ||
    (days.trim() !== "" && work.days === null);
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (!invalid && !pending) onSubmit(work);
      }}
    >
      <fieldset>
        <legend className="font-bold">What did it take? (optional)</legend>
        <p className="text-sm text-muted-foreground">{note}</p>
        <div className="mt-3 grid grid-cols-3 gap-3">
          <Field label="Paid (₹)" value={paid} onChange={setPaid} />
          <Field label="Visits" value={visits} onChange={setVisits} />
          <Field label="Days" value={days} onChange={setDays} />
        </div>
      </fieldset>
      {invalid && (
        <p role="alert" className="mt-2 font-semibold text-red">
          Use plain numbers, for example 150 or 150.50 for the amount.
        </p>
      )}
      {problem && (
        <div className="mt-4">
          <Problem problem={problem} note="Your current plan is unchanged." />
        </div>
      )}
      <Button
        type="submit"
        size="lg"
        className="mt-5 w-full"
        disabled={pending || invalid}
      >
        {pending ? "Updating your plan…" : submit}
      </Button>
    </form>
  );
}

function Field({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="text-sm font-semibold">
        {label}
      </label>
      <input
        id={id}
        inputMode="decimal"
        autoComplete="off"
        maxLength={10}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="mt-1 h-11 w-full rounded-lg border border-input px-3 font-mono"
      />
    </div>
  );
}

/** What the plan uses, and what the office would accept instead. */
function StepRequirements({
  step,
  response,
  nameOf,
}: {
  step: PlanStep;
  response: PlanResponse;
  nameOf: NameOf;
}) {
  const { analysis, held } = response.result;
  const route = analysis.routes.find((entry) => entry.id === step.route);
  const used = new Set(step.uses.flatMap((use) => use.items));
  return (
    <div className="space-y-5">
      {route?.groups.length ? (
        <ol className="space-y-4">
          {route.groups.map((group, index) => (
            <li key={index}>
              <p className="font-bold">
                {group.purpose ?? `Requirement ${index + 1}`}
                {group.options.length > 1 &&
                  ` (any ${group.at_least} of ${group.options.length})`}
              </p>
              <ul className="mt-1 space-y-1">
                {group.options.map((item) => (
                  <li key={item} className="flex flex-wrap items-center gap-2">
                    {nameOf(item)}
                    {held.includes(item) ? (
                      <Status tone="good">You have it</Status>
                    ) : used.has(item) ? (
                      <Status tone="pending">From an earlier step</Status>
                    ) : (
                      <span className="text-sm text-muted-foreground">
                        also accepted
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ol>
      ) : (
        <p>Nothing. You can apply without any document.</p>
      )}
      {route?.one_item_per_group && (
        <p className="text-sm">One document cannot be used for two of these.</p>
      )}
      {route && route.conditions.length > 0 && (
        <div>
          <p className="font-bold">Who it is for</p>
          <ul className="list-disc pl-5">
            {route.conditions.map((condition) => (
              <li key={condition.fact}>
                {question(condition.description)} ({ANSWERS[condition.answer].toLowerCase()})
              </li>
            ))}
          </ul>
        </div>
      )}
      {step.after.length > 0 && (
        <p>
          <strong>Comes after: </strong>
          {list(
            response.result
              .plan!.steps.filter((other) => step.after.includes(other.route))
              .map((other) => nameOf(other.obtains)),
          )}
        </p>
      )}
      {step.limitations.length > 0 && (
        <div>
          <p className="font-bold">Limitations</p>
          <ul className="list-disc pl-5">
            {step.limitations.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
