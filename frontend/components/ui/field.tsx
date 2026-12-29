"use client";

import { useId, type ComponentProps } from "react";

/** A short text field with its label. */
export function Field({
  label,
  value,
  onChange,
  ...props
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
} & Pick<ComponentProps<"input">, "type" | "min" | "max" | "placeholder" | "required">) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="text-sm font-semibold">
        {label}
      </label>
      <input
        inputMode={props.type === "date" ? undefined : "decimal"}
        autoComplete="off"
        maxLength={10}
        {...props}
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="mt-1 h-11 w-full rounded-lg border border-input bg-card px-3 font-mono"
      />
    </div>
  );
}
