"use client";

import { useId, useState } from "react";

import { Button } from "@/components/ui/button";

/**
 * Free text in place of the checklist. It stays switched off until there is something that can
 * read it: pass `onSubmit` then. The text is never stored and never planned with directly.
 */
export function DescribeInput({
  onSubmit,
}: {
  onSubmit?: (text: string) => Promise<void>;
}) {
  const id = useId();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const available = onSubmit !== undefined;
  return (
    <form
      onSubmit={async (event) => {
        event.preventDefault();
        if (!onSubmit || !text.trim()) return;
        setBusy(true);
        await onSubmit(text).finally(() => setBusy(false));
      }}
    >
      <label htmlFor={id} className="font-bold">
        Describe it in your own words
      </label>
      <p id={`${id}-note`} className="text-sm text-muted-foreground">
        {available
          ? "You check every answer before it is used. Leave out ID numbers."
          : "Not available yet. Please use the questions on this page, which cover everything the planner needs."}
      </p>
      <textarea
        id={id}
        aria-describedby={`${id}-note`}
        value={text}
        onChange={(event) => setText(event.target.value)}
        disabled={!available}
        rows={2}
        maxLength={2000}
        className="mt-2 w-full rounded-lg border border-input bg-card p-3 disabled:cursor-not-allowed disabled:border-border disabled:bg-muted"
      />
      {available && (
        <Button type="submit" variant="outline" disabled={busy || !text.trim()}>
          Fill in the checklist
        </Button>
      )}
    </form>
  );
}
