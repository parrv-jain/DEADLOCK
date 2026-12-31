"use client";

import { ListChecks, MessageSquareText } from "lucide-react";
import { useId } from "react";

import { Notice } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Choice } from "@/components/ui/choice";
import type { Method } from "@/lib/session";

/** What is known about AI help: null while it is being asked for. */
export type AiHelp = {
  available: boolean | null;
  /** AI help exists, but real cases may not be sent to it. */
  demonstrationOnly?: boolean;
  onRetry?: () => void; // Only if asking failed.
};

/** The two ways to fill in the case. The manual one always works. */
export function MethodPicker({
  method,
  help,
  onPick,
}: {
  method: Method | null;
  help: AiHelp;
  onPick: (method: Method) => void;
}) {
  const name = useId();
  const off = help.available === false;
  return (
    <fieldset>
      <legend className="mb-3 text-xl font-bold">
        How do you want to start?
      </legend>
      <div className="grid gap-3 sm:grid-cols-2">
        <Choice
          type="radio"
          name={name}
          checked={method === "describe" && !off}
          disabled={help.available !== true}
          onChange={() => onPick("describe")}
          icon={MessageSquareText}
          title="Describe My Situation"
          text="AI-assisted. Write in your own words, in English, Hindi or Hinglish. You check everything it understood."
        />
        <Choice
          type="radio"
          name={name}
          checked={method === "manual" || off}
          onChange={() => onPick("manual")}
          icon={ListChecks}
          title="Enter Details Manually"
          text="Answer the questions step by step. Works without AI."
        />
      </div>
      {off && (
        <div className="mt-3">
          <Notice
            title={
              help.demonstrationOnly
                ? "AI help is only open for the demonstration for now"
                : "AI help is not available right now"
            }
            action={
              help.onRetry && (
                <Button variant="outline" size="sm" onClick={help.onRetry}>
                  Check again
                </Button>
              )
            }
          >
            {help.demonstrationOnly
              ? "It uses an external AI service, so please do not describe a real case. Enter your details manually. You can try the description with an invented story in the demonstration."
              : "Please enter your details manually. The plan is exactly the same."}
          </Notice>
        </div>
      )}
    </fieldset>
  );
}
