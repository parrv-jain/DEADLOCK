"use client";

import { useRouter } from "next/navigation";

import { Loading, Notice, Problem } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { paths } from "@/lib/api/client";
import type { ExampleCaseInfo, ExampleCaseList } from "@/lib/api/schema";
import { useApi, useSession } from "@/lib/hooks";
import { INCIDENTS } from "@/lib/labels";
import { sessionStore } from "@/lib/session";

/** Kept apart from the demonstrations: the people are invented, but the rules are not. */
export function ExampleCases() {
  const router = useRouter();
  const { data, problem, retry } = useApi(paths.exampleCases());
  const { pending } = useSession();
  return (
    <section aria-labelledby="real-rules" className="mt-16 border-t pt-12">
      <p className="font-semibold text-amber">Real-world research</p>
      <h2 id="real-rules" className="text-3xl font-bold tracking-tight">
        Invented people, real rules
      </h2>
      {problem ? (
        <div className="mt-4">
          <Problem problem={problem} onRetry={retry} />
        </div>
      ) : data ? (
        <ExampleCards
          listing={data}
          busy={pending !== null}
          onOpen={(example) => {
            sessionStore.loadExample(example);
            router.push("/start");
          }}
        />
      ) : (
        <Loading>Loading examples…</Loading>
      )}
    </section>
  );
}

export function ExampleCards({
  listing,
  busy,
  onOpen,
}: {
  listing: ExampleCaseList;
  busy: boolean;
  onOpen: (example: ExampleCaseInfo) => void;
}) {
  return (
    <>
      <div className="mt-3">
        <Notice tone="pending" title={listing.notice}>
          Only rules that a person has verified make a plan. For everything else
          you see which leads exist and what is missing.
        </Notice>
      </div>
      <ul className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {listing.examples.map((example) => (
          <li
            key={example.id}
            className="flex flex-col rounded-xl border bg-card p-5 shadow-card"
          >
            <p className="text-sm font-semibold text-amber">
              {INCIDENTS[example.incident].title}
            </p>
            <h3 className="mt-1 text-lg font-bold">{example.title}</h3>
            <p className="mt-1 flex-1 text-muted-foreground">
              {example.description}
            </p>
            <Button
              variant="outline"
              className="mt-4 self-start"
              disabled={busy}
              aria-label={`Load ${example.title}`}
              onClick={() => onOpen(example)}
            >
              Load
            </Button>
          </li>
        ))}
      </ul>
    </>
  );
}
