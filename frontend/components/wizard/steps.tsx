"use client";

import { Pencil } from "lucide-react";
import { useId, type ReactNode } from "react";

import { DescribeInput } from "@/components/describe-input";
import { PreferencePicker } from "@/components/preference-picker";
import { Notice, Panel } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Choice } from "@/components/ui/choice";
import { FactInput } from "@/components/ui/fact-input";
import type { Catalogue, CatalogueItem } from "@/lib/api/schema";
import { answerText } from "@/lib/format";
import { INCIDENTS, OBJECTIVES } from "@/lib/labels";
import type { Draft, Incident } from "@/lib/session";
import { setFact, setHeld, toggle } from "@/lib/wizard";

export type StepProps = {
  draft: Draft;
  catalogue: Catalogue;
  update: (change: (draft: Draft) => Draft) => void;
  goTo: (step: number) => void;
};

export function HappenedStep({ draft, update }: StepProps) {
  const name = useId();
  const area = useId();
  if (draft.scenario) {
    return (
      <Notice title={draft.scenario.title}>
        This part of the story belongs to the demonstration. You can change
        everything in the next steps.
      </Notice>
    );
  }
  return (
    <div className="space-y-8">
      <fieldset>
        <legend className="mb-3 text-muted-foreground">
          This only labels your plan. It does not change which rules apply.
        </legend>
        <div className="grid gap-3 sm:grid-cols-2">
          {(Object.keys(INCIDENTS) as Incident[]).map((incident) => (
            <Choice
              key={incident}
              type="radio"
              name={name}
              checked={draft.incident === incident}
              onChange={() => update((d) => ({ ...d, incident }))}
              title={INCIDENTS[incident].title}
              text={INCIDENTS[incident].text}
            />
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend className="mb-3 text-xl font-bold">Where do you apply?</legend>
        <div className="grid gap-3 sm:grid-cols-2">
          <Choice
            type="radio"
            name={area}
            checked={draft.case.jurisdiction === "delhi"}
            onChange={() =>
              update((d) => ({
                ...d,
                case: { ...d.case, jurisdiction: "delhi" },
              }))
            }
            title="Delhi"
            text="Delhi and national rules."
          />
          <Choice
            type="radio"
            name={area}
            checked={draft.case.jurisdiction === "national"}
            onChange={() =>
              update((d) => ({
                ...d,
                case: { ...d.case, jurisdiction: "national" },
              }))
            }
            title="Elsewhere in India"
            text="National rules only. Other states are not covered yet."
          />
        </div>
      </fieldset>
      <DescribeInput />
    </div>
  );
}

export function HaveStep({ draft, catalogue, update }: StepProps) {
  const pick = (item: string) =>
    update((d) => ({ ...d, case: setHeld(d.case, item) }));
  return (
    <div className="space-y-10">
      <p className="text-lg text-muted-foreground">
        Tick everything that survived. If you have nothing, just continue.
      </p>
      <ItemChoices
        title="Documents and copies"
        items={catalogue.documents}
        chosen={draft.case.held}
        onPick={pick}
      />
      <ItemChoices
        title="Other evidence and things you can use"
        items={catalogue.evidence}
        chosen={draft.case.held}
        onPick={pick}
      />
      {catalogue.questions.length > 0 && (
        <section>
          <h2 className="text-xl font-bold">A few questions</h2>
          <p className="text-muted-foreground">
            They decide which routes apply to you. An open question never counts
            as a yes.
          </p>
          <div className="mt-3 divide-y rounded-xl border bg-card px-4 shadow-card">
            {catalogue.questions.map((question) => (
              <div key={question.id} className="py-4">
                <FactInput
                  question={question}
                  value={draft.case.facts[question.id]}
                  onChange={(value) =>
                    update((d) => ({
                      ...d,
                      case: setFact(d.case, question.id, value),
                    }))
                  }
                />
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

function ItemChoices({
  title,
  items,
  chosen,
  onPick,
}: {
  title: string;
  items: CatalogueItem[];
  chosen: string[];
  onPick: (item: string) => void;
}) {
  if (!items.length) return null;
  return (
    <fieldset>
      <legend className="mb-3 text-xl font-bold">{title}</legend>
      <div className="grid gap-3 sm:grid-cols-2">
        {items.map((item) => (
          <Choice
            key={item.id}
            type="checkbox"
            checked={chosen.includes(item.id)}
            onChange={() => onPick(item.id)}
            title={item.name}
            text={item.description}
          />
        ))}
      </div>
    </fieldset>
  );
}

export function GoalsStep({ draft, catalogue, update }: StepProps) {
  const goals = [...catalogue.documents, ...catalogue.benefits].filter(
    (item) => item.is_goal,
  );
  if (!goals.length) {
    return (
      <Notice title="These rules contain nothing that can be recovered">
        Try a demonstration instead.
      </Notice>
    );
  }
  return (
    <GoalChoices
      goals={goals}
      held={draft.case.held}
      chosen={draft.case.goals}
      onPick={(item) =>
        update((d) => ({
          ...d,
          case: { ...d.case, goals: toggle(d.case.goals, item) },
        }))
      }
    />
  );
}

export function GoalChoices({
  goals,
  held,
  chosen,
  onPick,
}: {
  goals: CatalogueItem[];
  held: string[];
  chosen: string[];
  onPick: (item: string) => void;
}) {
  return (
    <fieldset>
      <legend className="mb-3 text-lg text-muted-foreground">
        Choose all that you need. Anything required along the way is added to the
        plan by itself.
      </legend>
      <div className="grid gap-3 sm:grid-cols-2">
        {goals.map((item) => (
          <Choice
            key={item.id}
            type="checkbox"
            checked={chosen.includes(item.id)}
            disabled={held.includes(item.id)}
            onChange={() => onPick(item.id)}
            title={item.name}
            text={held.includes(item.id) ? "You have this." : item.description}
            aside={
              item.verified_routes === 0 && (
                <span className="mt-1 block text-sm font-semibold text-amber">
                  Unverified leads only, no plan yet
                </span>
              )
            }
          />
        ))}
      </div>
    </fieldset>
  );
}

export function MattersStep({ draft, update }: StepProps) {
  return (
    <PreferencePicker
      value={draft.preferences}
      onChange={(preferences) => update((d) => ({ ...d, preferences }))}
    />
  );
}

export function ConfirmStep({ draft, catalogue, goTo }: StepProps) {
  const { case: current, preferences } = draft;
  const names = new Map(
    [...catalogue.documents, ...catalogue.evidence, ...catalogue.benefits].map(
      (item) => [item.id, item.name],
    ),
  );
  const nameOf = (id: string) => names.get(id) ?? id;
  const answered = catalogue.questions.filter((q) => q.id in current.facts);
  const open = catalogue.questions.length - answered.length;
  return (
    <div className="space-y-4">
      <p className="text-lg text-muted-foreground">
        The plan is based on exactly these answers. Correct anything that is
        wrong.
      </p>
      <Panel className="divide-y py-0 sm:py-0">
        <Answers title="What happened" onEdit={() => goTo(0)}>
          <p>
            {draft.scenario
              ? `Demonstration: ${draft.scenario.title}`
              : draft.incident && INCIDENTS[draft.incident].title}
            {!draft.scenario &&
              (current.jurisdiction === "delhi"
                ? ", applying in Delhi"
                : ", applying outside Delhi")}
          </p>
        </Answers>
        <Answers title="What you have" onEdit={() => goTo(1)}>
          <Names ids={current.held} nameOf={nameOf} empty="Nothing" />
        </Answers>
        <Answers title="Your answers" onEdit={() => goTo(1)}>
          <ul className="space-y-1">
            {answered.map((question) => (
              <li key={question.id}>
                {question.name}{" "}
                <strong>{answerText(current.facts[question.id])}</strong>
              </li>
            ))}
            {open > 0 && (
              <li className="text-muted-foreground">
                {open === 1
                  ? "1 question is open"
                  : `${open} questions are open`}
                . Routes that depend on them are left out.
              </li>
            )}
          </ul>
        </Answers>
        <Answers title="What you need" onEdit={() => goTo(2)}>
          <Names ids={current.goals} nameOf={nameOf} empty="Nothing chosen" />
        </Answers>
        <Answers title="What matters most" onEdit={() => goTo(3)}>
          <p>{OBJECTIVES[preferences.objective].title}</p>
        </Answers>
        {(current.refused_routes.length > 0 || current.history.length > 0) && (
          <div className="py-4 text-muted-foreground">
            Refusals and finished steps from your current plan are kept.
          </div>
        )}
      </Panel>
      <p className="text-sm text-muted-foreground">
        These ticked answers are sent to the planning service, which does not
        store them. A copy stays in this browser tab until you close it or start
        over.
      </p>
    </div>
  );
}

function Answers({
  title,
  onEdit,
  children,
}: {
  title: string;
  onEdit: () => void;
  children: ReactNode;
}) {
  return (
    <div className="flex items-start gap-4 py-4">
      <div className="grid min-w-0 flex-1 gap-1 sm:grid-cols-[11rem_1fr]">
        <h2 className="font-bold">{title}</h2>
        <div>{children}</div>
      </div>
      <Button
        variant="ghost"
        size="sm"
        onClick={onEdit}
        aria-label={`Change: ${title}`}
      >
        <Pencil aria-hidden />
        Change
      </Button>
    </div>
  );
}

function Names({
  ids,
  nameOf,
  empty,
}: {
  ids: string[];
  nameOf: (id: string) => string;
  empty: string;
}) {
  if (!ids.length) return <p>{empty}</p>;
  return (
    <ul>
      {ids.map((id) => (
        <li key={id}>{nameOf(id)}</li>
      ))}
    </ul>
  );
}
