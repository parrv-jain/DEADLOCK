"use client";

import { MessageSquareQuote, TriangleAlert } from "lucide-react";
import { useId, type ReactNode } from "react";

import { GoalChoices } from "@/components/wizard/goal-choices";
import { Notice, Panel, Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { FactInput } from "@/components/ui/fact-input";
import { Segmented } from "@/components/ui/segmented";
import type {
  CaseState,
  Catalogue,
  Contradiction,
  ExtractResponse,
  Jurisdiction,
  Language,
  Objective,
} from "@/lib/api/schema";
import { answerText, count } from "@/lib/format";
import { INCIDENTS, OBJECTIVES } from "@/lib/labels";
import { excerpts, heldAfter, openPoints, type Review } from "@/lib/review";
import type { Incident } from "@/lib/session";

const HAVE: { label: string; value: boolean | null }[] = [
  { label: "I have it", value: true },
  { label: "I do not", value: false },
  { label: "Not sure", value: null },
];
const AREAS: Record<Jurisdiction, string> = {
  delhi: "Delhi",
  national: "Elsewhere in India",
};
const LANG: Record<Language, string | undefined> = {
  en: "en",
  hi: "hi",
  hinglish: "hi-Latn",
  other: undefined,
};

/** Everything that was understood, to check and correct. Nothing here is an answer yet. */
export function ReviewPanel({
  found,
  review,
  current,
  catalogue,
  onChange,
  onAccept,
  onBack,
  onManual,
}: {
  found: ExtractResponse;
  review: Review;
  current: CaseState;
  catalogue: Catalogue;
  onChange: (change: (review: Review) => Review) => void;
  onAccept: () => void;
  onBack: () => void;
  onManual: () => void;
}) {
  const said = excerpts(found);
  const lang = LANG[found.language];
  const conflicts = new Map(found.contradictions.map((c) => [c.id, c]));
  const doubts = new Map(
    found.ambiguities.flatMap((doubt) =>
      [...doubt.items, ...doubt.facts].map((id) => [id, doubt.message]),
    ),
  );
  const suggested = new Map<string, boolean | number>([
    ...found.items.map((i): [string, boolean] => [i.id, i.status === "have"]),
    ...found.facts.map((f): [string, boolean | number] => [f.id, f.value]),
  ]);
  const confirmed = (id: string) =>
    current.held.includes(id) || id in current.facts;
  const asked = new Map(found.questions.map((q) => [q.id, q]));
  const open = openPoints(found, review);
  const general = found.ambiguities.filter(
    (doubt) => !doubt.items.length && !doubt.facts.length,
  );

  const things = [...catalogue.documents, ...catalogue.evidence];
  const mentioned = things.filter((item) => item.id in review.have);
  const others = things.filter(
    (item) => !(item.id in review.have) && !current.held.includes(item.id),
  );
  const kept = current.held.filter((id) => !(id in review.have)).length;
  const questions = catalogue.questions.filter((q) => q.id in review.facts);
  const goals = [...catalogue.documents, ...catalogue.benefits].filter(
    (item) => item.is_goal,
  );
  const goalWords = new Map(found.goals.map((goal) => [goal.id, goal]));

  /** Where an entry comes from, and what is wrong with it. */
  function origin(id: string, value: boolean | number | null) {
    const conflict = conflicts.get(id);
    const doubt = doubts.get(id);
    const settled = value !== null;
    return (
      <span className="mt-1 block space-y-1">
        {conflict ? (
          <>
            <Status tone={settled ? "pending" : "blocked"} icon={TriangleAlert}>
              Does not fit together
            </Status>
            <span className="block" lang={lang}>
              {conflict.message}
            </span>
            <Earlier conflict={conflict} />
          </>
        ) : doubt && !settled ? (
          <>
            <Status tone="blocked" icon={TriangleAlert}>
              Not clear
            </Status>
            <span className="block" lang={lang}>
              {doubt}
            </span>
          </>
        ) : suggested.has(id) && suggested.get(id) === value ? (
          confirmed(id) ? (
            <Status tone="good">Same as your earlier answer</Status>
          ) : (
            <Suggested />
          )
        ) : settled ? (
          <Status tone="good">Your answer</Status>
        ) : (
          <Status tone="neutral">Not answered yet</Status>
        )}
        {said.get(id)?.map((words) => (
          <Words key={words} lang={lang}>
            {words}
          </Words>
        ))}
      </span>
    );
  }

  return (
    <div className="space-y-8">
      <p className="text-lg text-muted-foreground">
        These are suggestions from your description, not answers yet. Correct
        what is wrong. Your own words stand beside each one.
      </p>

      {open.length > 0 && (
        <Notice
          tone="blocked"
          title={
            open.length === 1
              ? "1 point needs your decision"
              : `${open.length} points need your decision`
          }
        >
          They are marked below. Whatever you leave open does not count as a
          yes.
        </Notice>
      )}
      {general.map((doubt) => (
        <Notice key={doubt.message} tone="pending" title="Not clear">
          <span lang={lang}>{doubt.message}</span>
          {doubt.excerpt && <Words lang={lang}>{doubt.excerpt}</Words>}
        </Notice>
      ))}
      {found.warnings.length > 0 && (
        <Notice tone="pending" title="Please note">
          <ul className="list-disc space-y-1 pl-5">
            {found.warnings.map((warning) => (
              <li key={warning.code}>{warning.message}</li>
            ))}
          </ul>
        </Notice>
      )}

      <Section title="What happened">
        <div className="grid gap-5 sm:grid-cols-3">
          <Picker<Incident>
            label="Kind of loss"
            value={review.incident}
            options={Object.entries(INCIDENTS).map(([value, { title }]) => [
              value as Incident,
              title,
            ])}
            suggestion={found.incident}
            lang={lang}
            onChange={(incident) => onChange((r) => ({ ...r, incident }))}
          />
          {current.mode === "verified" && (
            <Picker<Jurisdiction>
              label="Where you apply"
              value={review.area}
              options={Object.entries(AREAS).map(([value, title]) => [
                value as Jurisdiction,
                title,
              ])}
              suggestion={found.jurisdiction}
              lang={lang}
              onChange={(area) => onChange((r) => ({ ...r, area }))}
            />
          )}
          <Picker<Objective>
            label="What matters most"
            value={review.objective}
            options={Object.entries(OBJECTIVES).map(([value, { title }]) => [
              value as Objective,
              title,
            ])}
            suggestion={found.preference}
            lang={lang}
            onChange={(objective) => onChange((r) => ({ ...r, objective }))}
          />
        </div>
      </Section>

      <Section
        title="Documents and evidence"
        text="An original, a photocopy and a known number are different things."
      >
        {mentioned.length > 0 && (
          <div className="divide-y rounded-xl border bg-card px-4 shadow-card">
            {mentioned.map((item) => (
              <div key={item.id} className="py-4">
                <Segmented
                  legend={
                    <>
                      <span className="font-bold">{item.name}</span>
                      {origin(item.id, review.have[item.id])}
                    </>
                  }
                  options={HAVE}
                  value={review.have[item.id]}
                  onChange={(value) =>
                    onChange((r) => ({
                      ...r,
                      have: { ...r.have, [item.id]: value },
                    }))
                  }
                />
              </div>
            ))}
          </div>
        )}
        {kept > 0 && (
          <p className="text-muted-foreground">
            {count(kept, "earlier answer")} about what you have{" "}
            {kept === 1 ? "stays" : "stay"} as before.
          </p>
        )}
        <Adder
          label="Add something else you still have"
          options={others.map((item) => [item.id, item.name])}
          onAdd={(id) =>
            onChange((r) => ({ ...r, have: { ...r.have, [id]: true } }))
          }
        />
      </Section>

      <Section title="What you need back">
        <GoalChoices
          goals={goals}
          held={heldAfter(current, review)}
          chosen={review.goals}
          noteOf={(id) => {
            const goal = goalWords.get(id);
            return (
              goal && (
                <span className="mt-1 block space-y-1">
                  <Suggested>
                    {goal.basis === "lost"
                      ? "You lost this"
                      : "You asked for this"}
                  </Suggested>
                  <Words lang={lang}>{goal.excerpt}</Words>
                </span>
              )
            );
          }}
          onPick={(id) =>
            onChange((r) => ({
              ...r,
              goals: r.goals.includes(id)
                ? r.goals.filter((goal) => goal !== id)
                : [...r.goals, id],
            }))
          }
        />
      </Section>

      {questions.length > 0 && (
        <Section
          title="A few questions"
          text="They decide which routes apply to you. Skip what you do not know. It stays open and never counts as a yes."
        >
          <div className="divide-y rounded-xl border bg-card px-4 shadow-card">
            {questions.map((question) => {
              const value = review.facts[question.id];
              const translated = asked.get(question.id)?.question_translated;
              return (
                <div key={question.id} className="py-4">
                  <FactInput
                    question={question}
                    value={value ?? undefined}
                    note={
                      <>
                        {translated && (
                          <span className="block" lang={lang}>
                            {translated}
                          </span>
                        )}
                        {origin(question.id, value)}
                      </>
                    }
                    onChange={(answer) =>
                      onChange((r) => ({
                        ...r,
                        facts: { ...r.facts, [question.id]: answer },
                      }))
                    }
                  />
                </div>
              );
            })}
          </div>
        </Section>
      )}

      <Panel className="space-y-3">
        <p>
          <strong>Nothing is planned yet.</strong> Next you see your whole case
          once more. The plan is made only after you confirm it there.
        </p>
        <div className="flex flex-wrap items-center gap-3">
          <Button size="lg" onClick={onAccept}>
            Use these details
          </Button>
          <Button size="lg" variant="outline" onClick={onBack}>
            Change my description
          </Button>
          <Button size="lg" variant="link" onClick={onManual}>
            Discard and enter details manually
          </Button>
        </div>
      </Panel>
    </div>
  );
}

function Section({
  title,
  text,
  children,
}: {
  title: string;
  text?: string;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="space-y-3">
      <h2 id={id} className="text-xl font-bold">
        {title}
      </h2>
      {text && <p className="text-muted-foreground">{text}</p>}
      {children}
    </section>
  );
}

/** Marks everything that comes from AI and is not confirmed yet. */
function Suggested({
  children = "Suggested, please check",
}: {
  children?: ReactNode;
}) {
  return (
    <Status tone="pending" icon={MessageSquareQuote}>
      {children}
    </Status>
  );
}

function Words({ lang, children }: { lang?: string; children: string }) {
  return (
    <q
      lang={lang}
      className="block border-l-2 border-input pl-2 text-sm text-muted-foreground"
    >
      {children}
    </q>
  );
}

function Earlier({ conflict }: { conflict: Contradiction }) {
  if (conflict.confirmed === null) return null;
  const answer =
    conflict.subject === "item"
      ? "you have it"
      : answerText(conflict.confirmed).toLowerCase();
  return (
    <span className="block text-sm">
      Your earlier answer was “{answer}”. It stays unless you change it here.
    </span>
  );
}

function Picker<T extends string>({
  label,
  value,
  options,
  suggestion,
  lang,
  onChange,
}: {
  label: string;
  value: T | null;
  options: [T, string][];
  suggestion: { value: T; excerpt: string } | null;
  lang?: string;
  onChange: (value: T) => void;
}) {
  const id = useId();
  const other = suggestion && suggestion.value !== value;
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="font-bold">
        {label}
      </label>
      <select
        id={id}
        value={value ?? ""}
        onChange={(event) => onChange(event.target.value as T)}
        className="block h-11 w-full rounded-lg border border-input bg-card px-3"
      >
        {value === null && <option value="">Please choose</option>}
        {options.map(([option, title]) => (
          <option key={option} value={option}>
            {title}
          </option>
        ))}
      </select>
      {suggestion ? (
        <>
          {other ? (
            <Status tone="pending" icon={TriangleAlert}>
              Your description says:{" "}
              {options.find(([option]) => option === suggestion.value)?.[1]}
            </Status>
          ) : (
            <Suggested />
          )}
          <Words lang={lang}>{suggestion.excerpt}</Words>
        </>
      ) : (
        <span className="block text-sm text-muted-foreground">
          Not mentioned in your description.
        </span>
      )}
    </div>
  );
}

function Adder({
  label,
  options,
  onAdd,
}: {
  label: string;
  options: [string, string][];
  onAdd: (id: string) => void;
}) {
  const id = useId();
  if (!options.length) return null;
  return (
    <div>
      <label htmlFor={id} className="font-bold">
        {label}
      </label>
      <select
        id={id}
        value=""
        onChange={(event) => event.target.value && onAdd(event.target.value)}
        className="mt-1 block h-11 w-full max-w-md rounded-lg border border-input bg-card px-3"
      >
        <option value="">Choose from the list</option>
        {options.map(([value, name]) => (
          <option key={value} value={value}>
            {name}
          </option>
        ))}
      </select>
    </div>
  );
}
