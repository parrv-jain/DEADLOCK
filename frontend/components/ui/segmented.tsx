"use client";

import { useId, type ReactNode } from "react";

import { cn } from "@/lib/utils";

/** A question with a few short answers side by side. */
export function Segmented<T extends string | number | boolean | null>({
  legend,
  options,
  value,
  onChange,
}: {
  legend: ReactNode;
  options: { label: string; value: T }[];
  value: T;
  onChange: (value: T) => void;
}) {
  const name = useId();
  return (
    <fieldset className="flex flex-wrap items-center gap-x-6 gap-y-2">
      <legend className="float-left min-w-0 flex-1 basis-72">{legend}</legend>
      <div className="flex overflow-hidden rounded-lg border border-input">
        {options.map((option) => (
          <label
            key={option.label}
            className={cn(
              "flex min-h-11 cursor-pointer items-center border-l border-input px-4 font-semibold first:border-l-0 hover:bg-muted has-checked:bg-teal has-checked:text-white",
              "has-focus-visible:outline-3 has-focus-visible:-outline-offset-3 has-focus-visible:outline-amber",
            )}
          >
            <input
              type="radio"
              name={name}
              className="sr-only"
              checked={value === option.value}
              onChange={() => onChange(option.value)}
            />
            {option.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
