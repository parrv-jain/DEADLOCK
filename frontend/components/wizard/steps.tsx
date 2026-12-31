"use client";

import {
  MapPin,
  Map as MapIcon,
  Pencil,
  Search,
} from "lucide-react";
import { useId, useState, type ReactNode } from "react";

import { PreferencePicker } from "@/components/preference-picker";
import { Notice, Panel, Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Choice } from "@/components/ui/choice";
import { FactInput } from "@/components/ui/fact-input";
import { GoalChoices } from "@/components/wizard/goal-choices";
import type { Catalogue, CatalogueItem } from "@/lib/api/schema";
import { answerText, count } from "@/lib/format";
import { INCIDENT_ICONS } from "@/lib/incident-icon";
import { itemIcon } from "@/lib/item-icon";
import { INCIDENTS, OBJECTIVES } from "@/lib/labels";
import type { Draft, Incident } from "@/lib/session";
import { choose, setFact, setHeld, toggle } from "@/lib/wizard";

export type StepProps = {
  draft: Draft;
  catalogue: Catalogue;
  update: (change: (draft: Draft) => Draft) => void;
  goTo: (step: number) => void;
};

/** Short lists are easier to scan than to search. */
const SEARCH_FROM = 20;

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
              icon={INCIDENT_ICONS[incident]}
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
                chosen: choose(d, "area"),
              }))
            }
            icon={MapPin}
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
                chosen: choose(d, "area"),
              }))
            }
            icon={MapIcon}
            title="Elsewhere in India"
            text="National rules only. Other states are not covered yet."
          />
        </div>
      </fieldset>
    </div>
  );
}

export function HaveStep({ draft, catalogue, update }: StepProps) {
  const [search, setSearch] = useState("");
  const pick = (item: string) =>
    update((d) => ({ ...d, case: setHeld(d.case, item) }));
  const { held, facts } = draft.case;
  const total = catalogue.documents.length + catalogue.evidence.length;
  const wanted = search.trim().toLowerCase();
  const fits = (item: CatalogueItem) =>
    `${item.name} ${item.description}`.toLowerCase().includes(wanted);
  const documents = catalogue.documents.filter(fits);
  const evidence = catalogue.evidence.filter(fits);
  const answered = catalogue.questions.filter((q) => q.id in facts).length;
  return (
    <div className="space-y-10">
      <div className="space-y-4">
        <p className="text-lg text-muted-foreground">
          Tick everything that survived. If you have nothing, just continue.
        </p>
        <div className="flex flex-wrap items-center gap-3" aria-live="polite">
          <Status tone="good">{held.length} still there</Status>
          <Status tone="neutral">
            {total - held.length} not ticked, counted as missing
          </Status>
        </div>
        {total > SEARCH_FROM && (
          <label className="relative block max-w-md">
            <span className="sr-only">Search this list</span>
            <Search
              className="pointer-events-none absolute top-3 left-3 size-5 text-muted-foreground"
              aria-hidden
            />
            <input
              type="search"
              value={search}
              autoComplete="off"
              placeholder="Search, for example licence or mobile"
              onChange={(event) => setSearch(event.target.value)}
              className="h-11 w-full rounded-lg border border-input bg-card pr-3 pl-10"
            />
          </label>
        )}
        {!documents.length && !evidence.length && (
          <p role="status">
            Nothing in this list matches. If the office never asks for it, you
            do not need to enter it.
          </p>
        )}
      </div>
      <ItemChoices
        title="Documents and copies"
        text="A photocopy or a download is not the same as the original, so each has its own box."
        items={documents}
        chosen={held}
        onPick={pick}
      />
      <ItemChoices
        title="Other evidence and things you can use"
        text="Only tell us that you know a number. Never type the number itself."
        items={evidence}
        chosen={held}
        onPick={pick}
      />
      {catalogue.questions.length > 0 && (
        <section>
          <h2 className="text-xl font-bold">A few questions</h2>
          <p className="text-muted-foreground">
            They decide which routes apply to you. An open question never counts
            as a yes. {answered} of {catalogue.questions.length} answered.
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
  text,
  items,
  chosen,
  onPick,
}: {
  title: string;
  text: string;
  items: CatalogueItem[];
  chosen: string[];
  onPick: (item: string) => void;
}) {
  if (!items.length) return null;
  return (
    <fieldset>
      <legend className="mb-3">
        <span className="text-xl font-bold">{title}</span>
        <span className="block text-muted-foreground">{text}</span>
      </legend>
      <div className="grid gap-3 sm:grid-cols-2">
        {items.map((item) => (
          <Choice
            key={item.id}
            type="checkbox"
            checked={chosen.includes(item.id)}
            onChange={() => onPick(item.id)}
            icon={itemIcon(item)}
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

export function MattersStep({ draft, update }: StepProps) {
  return (
    <PreferencePicker
      value={draft.preferences}
      onChange={(preferences) =>
        update((d) => ({
          ...d,
          preferences,
          chosen: choose(d, "objective"),
        }))
      }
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
        {catalogue.questions.length > 0 && (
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
                {count(open, "question")} {open === 1 ? "is" : "are"} open.
                Routes that depend on them are left out.
              </li>
            )}
          </ul>
        </Answers>
        )}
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
