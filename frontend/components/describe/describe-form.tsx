"use client";

import { LoaderCircle, MessageSquareText, SendHorizontal } from "lucide-react";
import { useId } from "react";

import {
  IconTile,
  Notice,
  Panel,
  Problem,
  Status,
} from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import type { ApiProblem } from "@/lib/api/client";
import type { AiStatus } from "@/lib/api/schema";
import { EXAMPLES, looksLikeNumber } from "@/lib/review";
import { cn } from "@/lib/utils";

export function DescribeForm({
  text,
  status,
  fictional,
  examples,
  busy,
  problem,
  onChange,
  onSend,
  onStop,
  onManual,
}: {
  text: string;
  status: Pick<AiStatus, "provider" | "max_description_characters">;
  /** A demonstration: only an invented story belongs here. */
  fictional: boolean;
  examples: (typeof EXAMPLES)["real"] | null;
  busy: boolean;
  problem: ApiProblem | null;
  onChange: (text: string) => void;
  onSend: () => void;
  onStop: () => void;
  onManual: () => void;
}) {
  const id = useId();
  const most = status.max_description_characters;
  const length = text.trim().length;
  const tooLong = length > most;
  const isOwnText =
    length > 0 && !examples?.some((example) => example.text === text);
  return (
    <form
      className="space-y-5"
      aria-busy={busy}
      onSubmit={(event) => {
        event.preventDefault();
        if (length && !tooLong && !busy) onSend();
      }}
    >
      <div className="flex items-start gap-3">
        <IconTile icon={MessageSquareText} />
        <div className="rounded-2xl rounded-tl-sm border bg-card p-4 shadow-card">
          <p className="text-lg font-bold">
            Tell it as you would tell a friend.
          </p>
          <p className="text-muted-foreground">
            AI helps understand your situation. Recovery plans are generated
            using the deterministic recovery engine, not invented by AI. You
            check everything before it counts.
          </p>
        </div>
      </div>

      <Panel>
        <label htmlFor={id} className="text-xl font-bold">
          {fictional ? "An invented situation" : "Your situation"}
        </label>
        <p id={`${id}-hint`} className="text-muted-foreground">
          What happened, which documents are lost, what you still have, and what
          you need back. English, Hindi or Hinglish.
        </p>
        <textarea
          id={id}
          value={text}
          rows={7}
          readOnly={busy}
          autoComplete="off"
          aria-describedby={`${id}-hint ${id}-count ${id}-privacy`}
          aria-invalid={tooLong}
          onChange={(event) => onChange(event.target.value)}
          className="mt-2 w-full rounded-xl border border-input bg-background p-4 text-lg read-only:bg-muted aria-invalid:border-red"
        />
        <p
          id={`${id}-count`}
          className={cn(
            "text-right text-sm text-muted-foreground",
            tooLong && "font-bold text-red",
          )}
        >
          {length.toLocaleString("en-IN")} of {most.toLocaleString("en-IN")}{" "}
          characters{tooLong && ". Please shorten your text."}
        </p>
        {looksLikeNumber(text) && (
          <p role="alert" className="mt-1">
            <Status tone="blocked">
              This looks like an ID, phone or account number. Please delete it.
            </Status>
          </p>
        )}
      </Panel>

      {examples && !busy && (
        <div>
          <p className="font-bold" id={`${id}-examples`}>
            Not sure how to start? Use an example and change it
          </p>
          <ul
            aria-labelledby={`${id}-examples`}
            className="mt-2 flex flex-wrap gap-2"
          >
            {examples.map((example) => (
              <li key={example.code}>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={isOwnText}
                  aria-label={`Use the example in ${example.language}`}
                  onClick={() => onChange(example.text)}
                >
                  <span lang={example.code}>{example.language}</span>
                </Button>
              </li>
            ))}
          </ul>
          {isOwnText && (
            <p className="mt-1 text-sm text-muted-foreground">
              Examples would replace your own text, so they are switched off.
            </p>
          )}
        </div>
      )}

      <div id={`${id}-privacy`}>
        <Notice tone="pending" title="Read this before you send your text">
          <ul className="list-disc space-y-1 pl-5">
            {fictional && (
              <li>
                <strong>
                  This is a demonstration. Write an invented story only, nothing
                  about real people.
                </strong>
              </li>
            )}
            <li>
              Your text goes to <strong>{status.provider}</strong>, an external
              AI service. Depending on its terms, it may keep the text, use it
              to improve its products, and let people review it.
            </li>
            <li>
              <strong>
                Never write Aadhaar, PAN, passport or bank account numbers, OTPs
                or passwords.
              </strong>{" "}
              Leave out names and addresses too. We remove what looks like such
              a number before sending, but that does not catch everything.
            </li>
            <li>
              We do not store your text. It is gone when you reload this page.
            </li>
            <li>Only for people aged 18 or older.</li>
          </ul>
        </Notice>
      </div>

      {problem && (
        <Problem
          problem={problem}
          note="Your text and all earlier answers are still here."
          onRetry={length && !tooLong ? onSend : undefined}
        />
      )}

      <div className="flex flex-wrap items-center gap-3">
        {busy ? (
          <>
            <p role="status" className="flex items-center gap-3 font-bold">
              <LoaderCircle
                className="size-5 animate-spin text-teal"
                aria-hidden
              />
              Reading your description. This usually takes a few seconds…
            </p>
            <Button type="button" variant="outline" size="lg" onClick={onStop}>
              Stop
            </Button>
          </>
        ) : (
          <Button type="submit" size="lg" disabled={!length || tooLong}>
            <SendHorizontal aria-hidden />
            Analyse My Situation
          </Button>
        )}
        <Button type="button" variant="link" size="lg" onClick={onManual}>
          Enter details manually instead
        </Button>
      </div>
    </form>
  );
}
