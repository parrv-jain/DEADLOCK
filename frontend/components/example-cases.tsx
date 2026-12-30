"use client";

import { useRouter } from "next/navigation";

import { Loading, Notice, Problem } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { paths } from "@/lib/api/client";
import type { ExampleCaseInfo, ExampleCaseList } from "@/lib/api/schema";
import { useApi, useSession } from "@/lib/hooks";
import { sessionStore } from "@/lib/session";

/** Kept apart from the demonstrations: the people are invented, but the rules are not. */
export function ExampleCases() {
  const router = useRouter();
  const { data, problem, retry } = useApi(paths.exampleCases());
  const { pending } = useSession();
  return (
    <section aria-labelledby="real-rules" className="mt-14">
      <h2 id="real-rules" className="text-2xl font-bold">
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
          Until a person has verified the rules, these cases show which leads
          exist and what is missing, but no finished plan.
        </Notice>
      </div>
      <ul className="mt-4 divide-y rounded-xl border bg-card shadow-card">
        {listing.examples.map((example) => (
          <li
            key={example.id}
            className="flex flex-wrap items-center gap-x-6 gap-y-3 p-4"
          >
            <div className="min-w-0 flex-1 basis-72">
              <h3 className="font-bold">{example.title}</h3>
              <p className="text-muted-foreground">{example.description}</p>
            </div>
            <Button
              variant="outline"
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
