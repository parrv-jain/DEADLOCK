"use client";

import {
  FileText,
  KeyRound,
  LockKeyhole,
  LockKeyholeOpen,
  type LucideIcon,
} from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** Where each box stands in the picture, in the same proportions as the arrows below. */
const DOCUMENTS = [
  {
    name: "Citizen card",
    needs: "Needs the address letter",
    place: "top-0 left-1/2 -translate-x-1/2",
    step: 2,
  },
  {
    name: "Address letter",
    needs: "Needs the bank booklet",
    opened: "Accepts the statement",
    place: "top-[37%] right-0",
    step: 1,
  },
  {
    name: "Bank booklet",
    needs: "Needs the citizen card",
    place: "top-[37%] left-0",
    step: 3,
  },
];

const LOOP = [
  "M385 148 L352 112", // Address letter, needed for the card
  "M148 104 L117 140", // Card, needed for the booklet
];
const BACK = "M230 200 L262 200"; // Booklet, needed for the letter. This closes the loop.
const WAY_IN = "M385 296 L385 260"; // Statement, accepted for the letter

/** Explains the idea only. Real cases are always worked out by the backend. */
export function LoopExample() {
  const [open, setOpen] = useState(false);
  return (
    <figure className="rounded-2xl border bg-card p-4 text-ink shadow-lift sm:p-6">
      <div
        className={cn(
          "flex items-center gap-2 text-lg font-bold",
          open ? "text-teal" : "text-red",
        )}
      >
        {open ? (
          <LockKeyholeOpen className="size-5 shrink-0" aria-hidden />
        ) : (
          <LockKeyhole className="size-5 shrink-0" aria-hidden />
        )}
        <p aria-live="polite">
          {open
            ? "The loop is open: three steps in a clear order"
            : "Three documents, each waiting for the next"}
        </p>
      </div>

      <div className="relative mt-4 aspect-[5/4]">
        <svg
          viewBox="0 0 500 400"
          className="absolute inset-0 size-full"
          fill="none"
          strokeWidth="4"
          strokeLinecap="round"
          aria-hidden
        >
          <defs>
            {(["loop", "way", "off"] as const).map((id) => (
              <marker
                key={id}
                id={`arrow-${id}`}
                viewBox="0 0 10 10"
                refX="7"
                refY="5"
                markerWidth="5"
                markerHeight="5"
                orient="auto-start-reverse"
              >
                <path
                  d="M0 0 L10 5 L0 10 z"
                  className={
                    id === "loop"
                      ? "fill-red"
                      : id === "way"
                        ? "fill-teal"
                        : "fill-input"
                  }
                />
              </marker>
            ))}
          </defs>
          {LOOP.map((line) => (
            <path
              key={line}
              d={line}
              className={open ? "stroke-teal" : "stroke-red"}
              markerEnd={`url(#arrow-${open ? "way" : "loop"})`}
            />
          ))}
          <path
            d={BACK}
            className={open ? "stroke-input" : "stroke-red"}
            strokeDasharray={open ? "2 10" : undefined}
            markerEnd={`url(#arrow-${open ? "off" : "loop"})`}
          />
          <path
            d={WAY_IN}
            className={open ? "stroke-teal" : "stroke-input"}
            strokeDasharray={open ? undefined : "2 10"}
            markerEnd={`url(#arrow-${open ? "way" : "off"})`}
          />
        </svg>
        {DOCUMENTS.map((document) => (
          <Box
            key={document.name}
            icon={FileText}
            name={document.name}
            text={(open && document.opened) || document.needs}
            step={open ? document.step : null}
            className={cn(
              document.place,
              open ? "border-teal bg-teal-soft" : "border-red bg-red-soft",
            )}
          />
        ))}
        <Box
          icon={KeyRound}
          name="Neighbour’s statement"
          text={open ? "From outside the loop" : "Other evidence"}
          step={null}
          className={cn(
            "right-0 bottom-0",
            open ? "border-teal bg-teal text-white" : "border-dashed border-input bg-card",
          )}
        />
        <p className="absolute bottom-0 left-0 w-[46%] text-sm text-muted-foreground max-sm:text-[13px] max-sm:leading-4">
          Arrows lead from what you need to what you get.
        </p>
      </div>

      <Button
        className="mt-5 w-full"
        variant={open ? "outline" : "default"}
        onClick={() => setOpen(!open)}
      >
        {open ? "Take the statement away" : "Add the statement"}
      </Button>
      <figcaption className="mt-3 text-sm text-muted-foreground">
        Simplified illustration with fictional rules.
      </figcaption>
    </figure>
  );
}

function Box({
  icon: Icon,
  name,
  text,
  step,
  className,
}: {
  icon: LucideIcon;
  name: string;
  text: string;
  step: number | null;
  className: string;
}) {
  return (
    <div
      className={cn(
        "absolute flex h-[26%] w-[46%] items-center gap-2 rounded-lg border-2 px-2 transition-colors sm:px-3",
        className,
      )}
    >
      {step === null ? (
        <Icon className="size-5 shrink-0 max-sm:hidden" aria-hidden />
      ) : (
        <span className="grid size-6 shrink-0 place-items-center rounded-full bg-teal font-mono text-sm font-bold text-white">
          <span className="sr-only">Step </span>
          {step}
        </span>
      )}
      <p className="min-w-0 text-sm leading-tight max-sm:text-[13px]">
        <span className="block font-bold sm:text-base">{name}</span>
        {text}
      </p>
    </div>
  );
}
