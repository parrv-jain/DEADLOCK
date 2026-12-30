"use client";

import { useId, useState, type ReactNode } from "react";

import { Segmented } from "@/components/ui/segmented";
import type { CatalogueItem } from "@/lib/api/schema";
import { parseNumberAnswer } from "@/lib/format";

type Answer = boolean | number | null;
type Props = {
  question: Pick<CatalogueItem, "id" | "name" | "description" | "answer">;
  value: boolean | number | undefined;
  onChange: (value: Answer) => void;
  /** Shown below the question, for example where a suggested answer comes from. */
  note?: ReactNode;
};

const YES_NO: { label: string; value: boolean | null }[] = [
  { label: "Yes", value: true },
  { label: "No", value: false },
  { label: "Not sure", value: null },
];

/** One question from the catalogue. Leaving it open is always allowed. */
export function FactInput(props: Props) {
  return props.question.answer === "number" ? (
    <NumberFact {...props} />
  ) : (
    <YesNoFact {...props} />
  );
}

function YesNoFact({ question, value, onChange, note }: Props) {
  return (
    <Segmented<Answer>
      legend={
        <>
          <span className="font-bold">{question.name}</span>
          {question.description && (
            <span className="block text-sm text-muted-foreground">
              {question.description}
            </span>
          )}
          {note}
        </>
      }
      options={YES_NO}
      value={value ?? null}
      onChange={onChange}
    />
  );
}

function NumberFact({ question, value, onChange, note }: Props) {
  const id = useId();
  const [text, setText] = useState(value === undefined ? "" : String(value));
  const invalid = text.trim() !== "" && parseNumberAnswer(text) === null;
  return (
    <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
      <div className="min-w-0 flex-1 basis-72">
        <label htmlFor={id} className="font-bold">
          {question.name}
        </label>
        <p id={`${id}-note`} className="text-sm text-muted-foreground">
          {question.description} Leave empty if you are not sure.
        </p>
        {note}
        {invalid && (
          <p role="alert" className="text-sm font-semibold text-red">
            Enter a whole number from 0 to 999.
          </p>
        )}
      </div>
      <input
        id={id}
        inputMode="numeric"
        autoComplete="off"
        maxLength={3}
        value={text}
        aria-describedby={`${id}-note`}
        aria-invalid={invalid}
        onChange={(event) => {
          setText(event.target.value);
          onChange(parseNumberAnswer(event.target.value));
        }}
        className="h-11 w-24 rounded-lg border border-input bg-card px-3 font-mono text-lg aria-invalid:border-red"
      />
    </div>
  );
}
