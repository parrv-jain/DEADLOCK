"use client";

import { useId, useState } from "react";

import type { CatalogueItem } from "@/lib/api/schema";
import { parseNumberAnswer } from "@/lib/format";
import { cn } from "@/lib/utils";

type Answer = boolean | number | null;

/** One question from the catalogue. Leaving it open is always allowed. */
export function FactInput({
  question,
  value,
  onChange,
}: {
  question: Pick<CatalogueItem, "id" | "name" | "description" | "answer">;
  value: boolean | number | undefined;
  onChange: (value: Answer) => void;
}) {
  return question.answer === "number" ? (
    <NumberFact question={question} value={value} onChange={onChange} />
  ) : (
    <YesNoFact question={question} value={value} onChange={onChange} />
  );
}

function YesNoFact({
  question,
  value,
  onChange,
}: Parameters<typeof FactInput>[0]) {
  const name = useId();
  const options: [string, Answer][] = [
    ["Yes", true],
    ["No", false],
    ["Not sure", null],
  ];
  return (
    <fieldset className="flex flex-wrap items-center gap-x-6 gap-y-2">
      <legend className="float-left min-w-0 flex-1 basis-72">
        <span className="font-bold">{question.name}</span>
        {question.description && (
          <span className="block text-sm text-muted-foreground">
            {question.description}
          </span>
        )}
      </legend>
      <div className="flex overflow-hidden rounded-lg border border-input">
        {options.map(([label, option]) => (
          <label
            key={label}
            className={cn(
              "flex min-h-11 cursor-pointer items-center border-l border-input px-4 font-semibold first:border-l-0 hover:bg-muted has-checked:bg-teal has-checked:text-white",
              "has-focus-visible:outline-3 has-focus-visible:-outline-offset-3 has-focus-visible:outline-amber",
            )}
          >
            <input
              type="radio"
              name={name}
              className="sr-only"
              checked={(value ?? null) === option}
              onChange={() => onChange(option)}
            />
            {label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function NumberFact({
  question,
  value,
  onChange,
}: Parameters<typeof FactInput>[0]) {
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
