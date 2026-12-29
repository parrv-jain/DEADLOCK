import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** A large checkbox or radio button with a title and an explanation. */
export function Choice({
  type,
  name,
  checked,
  disabled,
  onChange,
  title,
  text,
  aside,
}: {
  type: "checkbox" | "radio";
  name?: string;
  checked: boolean;
  disabled?: boolean;
  onChange: () => void;
  title: string;
  text?: ReactNode;
  aside?: ReactNode;
}) {
  return (
    <label
      className={cn(
        "flex min-h-14 cursor-pointer items-start gap-3 rounded-lg border bg-card p-3 transition-colors hover:border-input has-checked:border-teal has-checked:bg-teal-soft has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-teal",
        disabled && "cursor-not-allowed bg-muted text-muted-foreground",
      )}
    >
      <input
        type={type}
        name={name}
        checked={checked}
        disabled={disabled}
        onChange={onChange}
        className="mt-1 size-5 shrink-0 accent-teal outline-none"
      />
      <span className="min-w-0 flex-1">
        <span className="font-bold">{title}</span>
        {text && (
          <span className="block text-sm text-muted-foreground">{text}</span>
        )}
        {aside}
      </span>
    </label>
  );
}
