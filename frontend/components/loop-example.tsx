"use client";

import { ArrowDown, ArrowLeft, FileText, KeyRound, LockKeyhole, LockKeyholeOpen } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const DOCUMENTS = [
  { name: "Citizen card", needs: "Needs an address letter" },
  { name: "Address letter", needs: "Needs a bank booklet" },
  { name: "Bank booklet", needs: "Needs a citizen card" },
];

/** Explains the idea only. Real cases are always worked out by the backend. */
export function LoopExample() {
  const [open, setOpen] = useState(false);
  // With the statement, the letter comes first, then the card, then the booklet.
  const order = [2, 1, 3];
  return (
    <figure className="rounded-xl border bg-card p-4 shadow-card sm:p-6">
      <div
        className={cn(
          "flex items-center gap-2 text-lg font-bold",
          open ? "text-teal" : "text-red",
        )}
      >
        {open ? (
          <LockKeyholeOpen className="size-5" aria-hidden />
        ) : (
          <LockKeyhole className="size-5" aria-hidden />
        )}
        <p aria-live="polite">
          {open ? "The loop is open" : "Three documents, each waiting for the next"}
        </p>
      </div>

      <ol className="relative mt-4 pr-9">
        {/* The way back from the last document to the first closes the loop. */}
        <span
          aria-hidden
          className={cn(
            "absolute top-9 right-2 bottom-9 w-7 rounded-r-xl border-2 border-l-0 border-red",
            open && "border-dashed border-input",
          )}
        >
          <ArrowLeft
            className={cn(
              "absolute -top-[13px] -left-1.5 size-6 text-red",
              open && "text-input",
            )}
          />
        </span>
        {DOCUMENTS.map((document, index) => (
          <li key={document.name}>
            <div
              className={cn(
                "flex items-center gap-3 rounded-lg border-2 p-3 transition-colors",
                open ? "border-teal/40 bg-teal-soft" : "border-red/40 bg-red-soft",
              )}
            >
              <FileText className="size-6 shrink-0" aria-hidden />
              <div className="min-w-0 flex-1">
                <p className="font-bold">{document.name}</p>
                <p className="text-sm">
                  {open && index === 1
                    ? "Accepts a neighbour’s statement instead"
                    : document.needs}
                </p>
              </div>
              {open && (
                <span className="shrink-0 font-mono text-sm font-bold text-teal">
                  Step {order[index]}
                </span>
              )}
            </div>
            {index < 2 && (
              <ArrowDown
                aria-hidden
                className={cn(
                  "mx-3 my-1 size-6",
                  open ? "text-input" : "text-red",
                )}
              />
            )}
          </li>
        ))}
      </ol>

      <div
        className={cn(
          "mt-5 flex items-center gap-3 rounded-lg border-2 border-dashed p-3 transition-colors",
          open ? "border-teal" : "border-input",
        )}
      >
        <KeyRound className="size-6 shrink-0 text-teal" aria-hidden />
        <p className="flex-1">
          <span className="font-bold">A signed statement from a neighbour</span>
          <br />
          <span className="text-sm">
            {open
              ? "Comes from outside the loop, so everything can follow."
              : "Other evidence that the address office accepts."}
          </span>
        </p>
      </div>
      <Button
        className="mt-4 w-full"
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
