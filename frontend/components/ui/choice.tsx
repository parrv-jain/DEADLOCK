import type { LucideIcon } from "lucide-react";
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
  icon: Icon,
  aside,
}: {
  type: "checkbox" | "radio";
  name?: string;
  checked: boolean;
  disabled?: boolean;
  onChange: () => void;
  title: string;
  text?: ReactNode;
  icon?: LucideIcon;
  aside?: ReactNode;
}) {
  return (
    <label
      className={cn(
        "group/choice flex min-h-14 cursor-pointer items-start gap-3 rounded-xl border bg-card p-4 shadow-card transition-colors hover:border-teal has-checked:border-teal has-checked:bg-teal-soft has-checked:ring-1 has-checked:ring-teal has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-teal",
        disabled && "cursor-not-allowed bg-muted text-muted-foreground shadow-none hover:border-border",
      )}
    >
      <input
        type={type}
        name={name}
        checked={checked}
        disabled={disabled}
        onChange={onChange}
        className="mt-0.5 size-5 shrink-0 accent-teal outline-none"
      />
      {Icon && (
        <Icon
          aria-hidden
          className="mt-0.5 size-5 shrink-0 text-muted-foreground group-has-checked/choice:text-teal"
        />
      )}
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
