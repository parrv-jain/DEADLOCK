"use client";

import { useState } from "react";

import { PreparationList } from "@/components/plan/preparation";
import {
  ProgressForm,
  StopForm,
  type Report,
} from "@/components/plan/progress-form";
import { Sources } from "@/components/rules/sources";
import { Problem } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import type { OpenStep } from "@/lib/actions";
import type { ApiProblem } from "@/lib/api/client";
import type { ChecklistEntry, PlanResponse } from "@/lib/api/schema";
import { date, list, parseCount, parseRupees, today } from "@/lib/format";
import type { ReplanEvent } from "@/lib/session";
import type { NameOf } from "@/lib/view";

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
  const { action, route } = open;
  const { result } = response;
  const step = result.plan?.steps.find((entry) => entry.route === route);
  const progress = response.progress.find((entry) => entry.route === route);
  const { title, obtains } = step ?? progress ?? {};
  if (!title || !obtains) return null;
  const obtained = nameOf(obtains);
  const form = { pending, problem };

  switch (action) {
    case "requirements":
      return (
        <Dialog open onClose={onClose} title="What you need" description={title}>
          <Requirements
            entry={response.checklist?.entries.find(
              (entry) => entry.route === route && entry.preparation,
            )}
            limitations={step?.limitations ?? []}
          />
          {step && step.after.length > 0 && (
            <p className="mt-5">
              <strong>Comes after: </strong>
              {list(
                result
                  .plan!.steps.filter((other) => step.after.includes(other.route))
                  .map((other) => nameOf(other.obtains)),
              )}
            </p>
          )}
        </Dialog>
      );
    case "source":
      return (
        <Dialog
          open
          onClose={onClose}
          title="Where this rule comes from"
          description={title}
        >
          <Sources sources={step?.sources ?? []} dataset={result.dataset} />
          <p className="mt-4 text-sm text-muted-foreground">
            Plan made with the rules as of {date(result.as_of)}.
          </p>
        </Dialog>
      );
    case "start":
      return (
        <Dialog
          open
          onClose={onClose}
          title="You have applied"
          description={`“${title}” counts as in progress from now on. Your ${obtained} counts only once you report that you have it.`}
        >
          <ProgressForm
            {...form}
            before={null}
            daysLeft={null}
            usual={{
              days: step?.duration_days ?? null,
              isEstimate: step?.duration_basis === "estimate",
              fee: step?.fee_paise ?? null,
            }}
            today={today()}
            submit="Applied, update my plan"
            onSubmit={(report: Report) =>
              onSend(
                { type: "application_started", route, ...report },
                `Applied: ${title}`,
              )
            }
          />
        </Dialog>
      );
    case "progress":
      return (
        <Dialog
          open
          onClose={onClose}
          title="How does it stand?"
          description={title}
        >
          <ProgressForm
            {...form}
            before={
              response.case.in_progress.find((entry) => entry.route === route) ??
              null
            }
            daysLeft={progress?.days_left ?? null}
            usual={{
              days: progress?.usual_days ?? null,
              isEstimate: progress?.usual_days_basis === "estimate",
              fee: progress?.fee_paid ? null : (progress?.fee_left_paise ?? null),
            }}
            today={today()}
            submit="Save and update my plan"
            onSubmit={(report: Report) =>
              onSend(
                { type: "progress_updated", route, ...report },
                `Progress: ${title}`,
              )
            }
          />
        </Dialog>
      );
    case "stop":
      return (
        <Dialog
          open
          onClose={onClose}
          title="Stop following this application?"
          description={title}
        >
          <StopForm
            {...form}
            onSubmit={(by_mistake) =>
              onSend(
                { type: "application_stopped", route, by_mistake },
                `${by_mistake ? "Not applied after all" : "Stopped"}: ${title}`,
              )
            }
          />
        </Dialog>
      );
    case "refused":
      return (
        <Dialog
          open
          onClose={onClose}
          title="The office refused"
          description={`“${title}” will not be suggested again, and you get a new plan for what is left.`}
        >
          <WorkForm
            {...form}
            submit="Refused, plan again"
            note={
              progress
                ? "Leave empty to use what you reported while it was in progress."
                : "Leave empty what you do not know."
            }
            onSubmit={(work) =>
              onSend(
                { type: "route_refused", route, ...work },
                `Refused: ${title}`,
              )
            }
          />
        </Dialog>
      );
    case "recovered":
      return (
        <Dialog
          open
          onClose={onClose}
          title={`You have your ${obtained}`}
          description="This step is done. The plan is updated for what is left."
        >
          <WorkForm
            {...form}
            submit="Recovered, update my plan"
            note={
              progress
                ? "Leave empty to use what you reported while it was in progress, and the rule for the rest."
                : "Leave a field empty to use the value from the rule."
            }
            onSubmit={(work) =>
              onSend(
                { type: "item_recovered", item: obtains, route, ...work },
                `Recovered: ${obtained}`,
              )
            }
          />
        </Dialog>
      );
  }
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

/** Everything the office asks for, and what is open about it. */
function Requirements({
  entry,
  limitations,
}: {
  entry?: ChecklistEntry;
  limitations: string[];
}) {
  if (!entry?.preparation) {
    return (
      <p>
        This plan was made with an earlier version of DEADLOCK. Make a new plan
        to see what it needs.
      </p>
    );
  }
  return (
    <div className="space-y-5">
      <PreparationList preparation={entry.preparation} />
      {[
        ["Limitations", limitations] as const,
        ["Confirm before you go", entry.to_confirm] as const,
      ].map(([heading, lines]) =>
        lines.length ? (
          <div key={heading}>
            <p className="font-bold">{heading}</p>
            <ul className="list-disc pl-5">
              {lines.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </div>
        ) : null,
      )}
    </div>
  );
}
