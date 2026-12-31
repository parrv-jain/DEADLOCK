"use client";

import {
  FileCheck2,
  FlaskConical,
  Flag,
  MessageCircleQuestionMark,
  RefreshCw,
} from "lucide-react";
import { useId, useState } from "react";

import { Panel, Problem } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { FactInput } from "@/components/ui/fact-input";
import { GoalChoices } from "@/components/wizard/goal-choices";
import type { ApiProblem } from "@/lib/api/client";
import type { Catalogue, PlanResponse, SuggestedEvent } from "@/lib/api/schema";
import { answerText } from "@/lib/format";
import type { ReplanEvent } from "@/lib/session";
import { usefulEvents } from "@/lib/view";
import { toggle } from "@/lib/wizard";

export type Update = "found" | "answer" | "goals";

/** Fictional events that the scenario itself suggests. */
export function Simulation({
  events,
  response,
  busy,
  onSend,
}: {
  events: SuggestedEvent[];
  response: PlanResponse;
  busy: boolean;
  onSend: (event: ReplanEvent, label: string) => void;
}) {
  const left = usefulEvents(events, response);
  if (!events.length) return null;
  return (
    <Panel aria-labelledby="simulate" className="border-plum/40">
      <h2
        id="simulate"
        className="flex items-center gap-2 text-lg font-bold text-plum"
      >
        <FlaskConical className="size-5" aria-hidden />
        What if…
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Try an event of this made-up case. The planner works out a new plan.
      </p>
      <ul className="mt-3 space-y-2">
        {left.map(({ label, event }) => (
          <li key={label}>
            <Button
              variant="outline"
              className="h-auto w-full justify-start text-left"
              disabled={busy}
              onClick={() => onSend(event, label)}
            >
              {label}
            </Button>
          </li>
        ))}
      </ul>
      {!left.length && <p className="mt-3">You have tried them all.</p>}
    </Panel>
  );
}

export function UpdatePanel({
  busy,
  onOpen,
}: {
  busy: boolean;
  onOpen: (update: Update) => void;
}) {
  return (
    <Panel aria-labelledby="update">
      <h2 id="update" className="flex items-center gap-2 text-lg font-bold">
        <RefreshCw className="size-5 text-teal" aria-hidden />
        Has something changed?
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Say so, and the plan is worked out again. You see before and after. For
        a refusal or a result, use the buttons at the application.
      </p>
      <div className="mt-3 space-y-2">
        {(
          [
            ["found", "I found or received something", FileCheck2],
            ["answer", "Correct an answer", MessageCircleQuestionMark],
            ["goals", "Change what I need", Flag],
          ] as const
        ).map(([update, label, Icon]) => (
          <Button
            key={update}
            variant="outline"
            className="h-auto w-full justify-start text-left"
            disabled={busy}
            onClick={() => onOpen(update)}
          >
            <Icon className="text-teal" aria-hidden />
            {label}
          </Button>
        ))}
      </div>
    </Panel>
  );
}

export function UpdateDialog({
  update,
  catalogue,
  response,
  pending,
  problem,
  onSend,
  onClose,
}: {
  update: Update;
  catalogue: Catalogue;
  response: PlanResponse;
  pending: boolean;
  problem: ApiProblem | null;
  onSend: (event: ReplanEvent, label: string) => void;
  onClose: () => void;
}) {
  const Form = { found: Found, answer: Correct, goals: Goals }[update];
  const title = {
    found: "What do you have now?",
    answer: "Correct an answer",
    goals: "What do you need?",
  }[update];
  return (
    <Dialog open onClose={onClose} title={title}>
      {problem && (
        <div className="mb-4">
          <Problem problem={problem} note="Your current plan is unchanged." />
        </div>
      )}
      <Form
        catalogue={catalogue}
        response={response}
        pending={pending}
        onSend={onSend}
      />
    </Dialog>
  );
}

type FormProps = {
  catalogue: Catalogue;
  response: PlanResponse;
  pending: boolean;
  onSend: (event: ReplanEvent, label: string) => void;
};

function Submit({ pending, disabled }: { pending: boolean; disabled: boolean }) {
  return (
    <Button
      type="submit"
      size="lg"
      className="mt-5 w-full"
      disabled={pending || disabled}
    >
      {pending ? "Updating your plan…" : "Update my plan"}
    </Button>
  );
}

function Found({ catalogue, response, pending, onSend }: FormProps) {
  const id = useId();
  const [item, setItem] = useState("");
  const groups = [
    ["Documents", catalogue.documents],
    ["Evidence and access", catalogue.evidence],
    ["Benefits", catalogue.benefits],
  ] as const;
  const { held } = response.result;
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        const found = groups
          .flatMap(([, items]) => items)
          .find((entry) => entry.id === item);
        if (found) {
          onSend({ type: "item_found", item }, `Now available: ${found.name}`);
        }
      }}
    >
      <label htmlFor={id} className="font-bold">
        Document or evidence
      </label>
      <p className="text-sm text-muted-foreground">
        For something from your plan, use the button on its card instead, so
        that fees and visits are counted.
      </p>
      <select
        id={id}
        value={item}
        onChange={(event) => setItem(event.target.value)}
        className="mt-2 h-11 w-full rounded-lg border border-input bg-card px-3"
      >
        <option value="">Choose…</option>
        {groups.map(([label, items]) => {
          const missing = items.filter((entry) => !held.includes(entry.id));
          return missing.length ? (
            <optgroup key={label} label={label}>
              {missing.map((entry) => (
                <option key={entry.id} value={entry.id}>
                  {entry.name}
                </option>
              ))}
            </optgroup>
          ) : null;
        })}
      </select>
      <Submit pending={pending} disabled={!item} />
    </form>
  );
}

function Correct({ catalogue, response, pending, onSend }: FormProps) {
  const id = useId();
  const { facts } = response.case;
  const [fact, setFact] = useState(
    // Open questions first: they are the likeliest reason to be here.
    (catalogue.questions.find((q) => !(q.id in facts)) ?? catalogue.questions[0])
      ?.id ?? "",
  );
  const [answers, setAnswers] = useState<
    Record<string, boolean | number | null>
  >({});
  const question = catalogue.questions.find((entry) => entry.id === fact);
  if (!question) return <p>These rules ask no questions.</p>;
  const known = facts[fact] ?? null;
  const value = fact in answers ? answers[fact] : known;
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSend(
          { type: "fact_corrected", fact, value },
          `${question.name} ${value === null ? "Not sure" : answerText(value)}`,
        );
      }}
    >
      <label htmlFor={id} className="font-bold">
        Question
      </label>
      <select
        id={id}
        value={fact}
        onChange={(event) => setFact(event.target.value)}
        className="mt-1 mb-5 h-11 w-full rounded-lg border border-input bg-card px-3"
      >
        {catalogue.questions.map((entry) => (
          <option key={entry.id} value={entry.id}>
            {entry.name} ({answerText(facts[entry.id])})
          </option>
        ))}
      </select>
      <FactInput
        key={fact}
        question={question}
        value={value ?? undefined}
        onChange={(next) => setAnswers({ ...answers, [fact]: next })}
      />
      <Submit pending={pending} disabled={value === known} />
    </form>
  );
}

function Goals({ catalogue, response, pending, onSend }: FormProps) {
  const before = response.case.goals;
  const [goals, setGoals] = useState(before);
  const same = [...goals].sort().join() === [...before].sort().join();
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSend({ type: "goals_changed", goals }, "Changed what you need");
      }}
    >
      <GoalChoices
        goals={[...catalogue.documents, ...catalogue.benefits].filter(
          (item) => item.is_goal,
        )}
        // A goal reached during the plan stays a goal and can still be removed.
        held={response.result.held.filter((item) => !before.includes(item))}
        chosen={goals}
        onPick={(item) => setGoals(toggle(goals, item))}
      />
      <Submit pending={pending} disabled={same || goals.length === 0} />
    </form>
  );
}
