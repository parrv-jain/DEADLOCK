"use client";

import { FlaskConical } from "lucide-react";
import { useRouter } from "next/navigation";

import {
  Loading,
  Notice,
  Panel,
  Problem,
  Status,
} from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import type { ScenarioSummary } from "@/lib/api/schema";
import { paths } from "@/lib/api/client";
import { count } from "@/lib/format";
import { useApi, useSession } from "@/lib/hooks";
import { sessionStore } from "@/lib/session";

const MAIN = "flood";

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
  const main = scenarios.find((scenario) => scenario.id === MAIN);
  const others = scenarios.filter((scenario) => scenario !== main);
  const facts = (scenario: ScenarioSummary) =>
    `${count(scenario.goals.length, "document")} to recover, ${
      scenario.held.length
        ? `${scenario.held.length} still there`
        : "nothing left to start with"
    }`;
  return (
    <>
      {main && (
        <Panel className="border-2 border-teal">
          <h2 className="text-2xl font-bold">{main.title}</h2>
          <p className="mt-2 max-w-3xl text-lg">{main.description}</p>
          <p className="mt-2 text-muted-foreground">{facts(main)}</p>
          <div className="mt-5 flex flex-wrap gap-3">
            <Button size="lg" disabled={busy} onClick={() => onOpen(main.id)}>
              Load this case
            </Button>
            {onDescribe && (
              <Button
                size="lg"
                variant="outline"
                disabled={busy}
                onClick={() => onDescribe(main.id)}
              >
                Describe it in your own words
              </Button>
            )}
          </div>
        </Panel>
      )}
      {others.length > 0 && (
        <section aria-labelledby="others">
          <h2 id="others" className="text-xl font-bold">
            Smaller examples
          </h2>
          <p className="text-muted-foreground">
            Each shows one behaviour of the planner, with documents named DOC_A,
            DOC_B and so on.
          </p>
          <ul className="mt-4 divide-y rounded-xl border bg-card shadow-card">
            {others.map((scenario) => (
              <li
                key={scenario.id}
                className="flex flex-wrap items-center gap-x-6 gap-y-3 p-4"
              >
                <div className="min-w-0 flex-1 basis-72">
                  <h3 className="font-bold">{scenario.title}</h3>
                  <p className="text-muted-foreground">
                    {scenario.description}
                  </p>
                  <p className="mt-1 text-sm">{facts(scenario)}</p>
                </div>
                <Button
                  variant="outline"
                  disabled={busy}
                  aria-label={`Load ${scenario.title}`}
                  onClick={() => onOpen(scenario.id)}
                >
                  Load
                </Button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
