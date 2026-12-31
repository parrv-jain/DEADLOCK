"use client";

import { ArrowRight, FlaskConical, Sparkles } from "lucide-react";
import { useRouter } from "next/navigation";

import {
  Loading,
  Notice,
  Problem,
  Status,
} from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import type { ScenarioSummary } from "@/lib/api/schema";
import { paths } from "@/lib/api/client";
import { FEATURED, groupDemos, SHOWS } from "@/lib/demos";
import { count } from "@/lib/format";
import { useApi, useSession } from "@/lib/hooks";
import { sessionStore } from "@/lib/session";

export function ScenarioPicker() {
  const router = useRouter();
  const { data, problem, retry } = useApi(paths.scenarios());
  const { pending, problem: loadProblem } = useSession();

  const ai = useApi(paths.aiStatus());

  async function open(id: string, describe = false) {
    if (await sessionStore.loadScenario(id, describe)) router.push("/start");
  }

  if (problem) {
    return (
      <div className="mt-8">
        <Problem problem={problem} onRetry={retry} />
      </div>
    );
  }
  if (!data) return <Loading>Loading demonstrations…</Loading>;
  return (
    <div className="mt-8 space-y-6">
      <p>
        <Status tone="neutral" icon={FlaskConical}>
          {data.notice}
        </Status>
      </p>
      {loadProblem && <Problem problem={loadProblem} />}
      <ScenarioCards
        scenarios={data.scenarios}
        busy={pending !== null}
        onOpen={open}
        onDescribe={
          ai.data?.available ? (id) => void open(id, true) : undefined
        }
      />
    </div>
  );
}

export function ScenarioCards({
  scenarios,
  busy,
  onOpen,
  onDescribe,
}: {
  scenarios: ScenarioSummary[];
  busy: boolean;
  onOpen: (id: string) => void;
  /** Only while AI help is available. */
  onDescribe?: (id: string) => void;
}) {
  if (scenarios.length === 0) {
    return (
      <Notice title="There are no demonstrations right now">
        The planning service did not offer any. You can still start with your
        own case.
      </Notice>
    );
  }
  const main = scenarios.find((scenario) => scenario.id === FEATURED);
  const facts = (scenario: ScenarioSummary) =>
    `${count(scenario.goals.length, "document")} to recover, ${
      scenario.held.length
        ? `${scenario.held.length} still there`
        : "nothing left to start with"
    }`;
  return (
    <div className="space-y-12">
      {main && (
        <section
          aria-labelledby="featured"
          className="on-navy grid gap-6 rounded-2xl bg-navy p-6 text-navy-muted shadow-lift sm:p-8 lg:grid-cols-[1fr_19rem] lg:gap-10"
        >
          <div>
            <p className="flex items-center gap-2 font-semibold text-mint">
              <Sparkles className="size-5" aria-hidden />
              Start with this one
            </p>
            <h2 id="featured" className="mt-2 text-3xl font-bold text-white">
              {main.title}
            </h2>
            <p className="mt-3 text-lg">{main.description}</p>
            <p className="mt-2 text-sm">{facts(main)}</p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Button
                size="lg"
                variant="mint"
                disabled={busy}
                onClick={() => onOpen(main.id)}
              >
                Load this case
                <ArrowRight aria-hidden />
              </Button>
              {onDescribe && (
                <Button
                  size="lg"
                  variant="outline-navy"
                  disabled={busy}
                  onClick={() => onDescribe(main.id)}
                >
                  Describe it in your own words
                </Button>
              )}
            </div>
          </div>
          <div className="rounded-xl bg-navy-raised p-5">
            <p className="font-bold text-white">Try this in two minutes</p>
            <ol className="mt-2 list-decimal space-y-2 pl-5">
              <li>Make the plan, and open the graph.</li>
              <li>Refuse the express counter. Compare before and after.</li>
              <li>Refuse the interview, then the neighbour’s statement.</li>
              <li>See the deadlock, and what would open it.</li>
            </ol>
          </div>
        </section>
      )}
      <section aria-labelledby="others" className="space-y-10">
        <h2 id="others" className="sr-only">
          Other demonstrations
        </h2>
        {groupDemos(scenarios).map((group) => (
          <div key={group.title} data-demos={group.title}>
            <h3 className="text-2xl font-bold">{group.title}</h3>
            <p className="text-muted-foreground">{group.text}</p>
            <ul className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {group.scenarios.map((scenario) => (
                <li
                  key={scenario.id}
                  className="flex flex-col rounded-xl border bg-card p-5 shadow-card"
                >
                  <h4 className="text-lg font-bold">{scenario.title}</h4>
                  <p className="mt-1 flex-1 text-muted-foreground">
                    {scenario.description}
                  </p>
                  {SHOWS[scenario.id] && (
                    <p className="mt-3 rounded-lg bg-teal-soft px-3 py-2 text-sm">
                      <strong className="text-teal">Shows: </strong>
                      {SHOWS[scenario.id]}
                    </p>
                  )}
                  <p className="mt-3 text-sm text-muted-foreground">
                    {facts(scenario)}
                  </p>
                  <Button
                    variant="outline"
                    className="mt-4 self-start"
                    disabled={busy}
                    aria-label={`Load ${scenario.title}`}
                    onClick={() => onOpen(scenario.id)}
                  >
                    Load
                    <ArrowRight aria-hidden />
                  </Button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </section>
    </div>
  );
}
