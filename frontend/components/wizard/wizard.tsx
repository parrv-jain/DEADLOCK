"use client";

import { ArrowLeft, Check } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { ModeBanner } from "@/components/mode-banner";
import { Loading, Problem } from "@/components/ui/basics";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  ConfirmStep,
  GoalsStep,
  HappenedStep,
  HaveStep,
  MattersStep,
  type StepProps,
} from "@/components/wizard/steps";
import { paths } from "@/lib/api/client";
import { useApi, useSession } from "@/lib/hooks";
import { emptyDraft, sessionStore, type Draft } from "@/lib/session";
import { cn } from "@/lib/utils";
import { firstOpenStep, fitsCatalogue, stepProblem, STEPS } from "@/lib/wizard";

const TITLES = [
  "What happened?",
  "What do you still have?",
  "What do you need to recover?",
  "What matters most to you?",
  "Is this right?",
];
const VIEWS = [HappenedStep, HaveStep, GoalsStep, MattersStep, ConfirmStep];

export function Wizard() {
  const router = useRouter();
  const { ready, draft, pending, problem } = useSession();
  const scenarioId = draft.case.scenario_id;
  const catalogue = useApi(ready ? paths.documents(scenarioId) : null);
  const [shown, setShown] = useState<string | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const step = draft.step;
  const before = useRef(step);

  // Tell screen readers and keyboard users that the page has changed.
  useEffect(() => {
    if (before.current !== step) heading.current?.focus();
    before.current = step;
  }, [step]);

  if (!ready) return <Loading>Opening your answers…</Loading>;

  const update = (change: (draft: Draft) => Draft) => {
    setShown(null);
    sessionStore.updateDraft(change);
  };
  const goTo = (next: number) =>
    update((current) => ({ ...current, step: next }));

  async function next() {
    const open = stepProblem(step, draft);
    if (open) {
      setShown(open);
      return;
    }
    if (step < STEPS.length - 1) {
      goTo(step + 1);
      return;
    }
    const first = firstOpenStep(draft);
    if (first !== null) {
      setShown(stepProblem(first, draft));
      return;
    }
    if (await sessionStore.confirm()) router.push("/plan");
  }

  const View = VIEWS[step];
  const last = step === STEPS.length - 1;
  const data = catalogue.data;
  return (
    <>
      <ModeBanner mode={draft.case.mode} scenario={draft.scenario} />
      <Progress step={step} onGo={goTo} />
      <h1
        ref={heading}
        tabIndex={-1}
        className="mt-6 text-3xl font-bold tracking-tight outline-none sm:text-4xl"
      >
        {TITLES[step]}
      </h1>

      <div className="mt-6">
        {catalogue.problem ? (
          <Problem
            problem={catalogue.problem}
            onRetry={catalogue.retry}
            note="Your answers so far are kept."
          />
        ) : !data ? (
          <Loading>Loading the checklist…</Loading>
        ) : !fitsCatalogue(draft, data) ? (
          <Problem
            problem={{
              kind: "rejected",
              message: "Some saved answers no longer fit the current rules.",
              details: [],
            }}
            onRetry={() => sessionStore.reset()}
            note="“Try again” starts over with an empty checklist."
          />
        ) : (
          <View
            {...({ draft, catalogue: data, update, goTo } satisfies StepProps)}
          />
        )}
      </div>

      <div className="mt-8 space-y-4">
        {shown && (
          <p role="alert" className="font-bold text-red">
            {shown}
          </p>
        )}
        {problem && (
          <Problem
            problem={problem}
            note="Nothing is lost. You can try again."
            onDismiss={sessionStore.dismissProblem}
          />
        )}
        <div className="flex flex-wrap items-center gap-3">
          {step > 0 && (
            <Button variant="outline" size="lg" onClick={() => goTo(step - 1)}>
              <ArrowLeft aria-hidden />
              Back
            </Button>
          )}
          <Button
            size="lg"
            onClick={next}
            disabled={!data || pending !== null}
          >
            {pending
              ? `${pending}…`
              : last
                ? "This is right, make my plan"
                : "Continue"}
          </Button>
          {draft.scenario ? (
            <Button
              variant="link"
              size="lg"
              disabled={pending !== null}
              onClick={() => update(emptyDraft)}
            >
              Use my own case instead
            </Button>
          ) : (
            <Link
              href="/demo"
              className={buttonVariants({ variant: "link", size: "lg" })}
            >
              Load a demonstration instead
            </Link>
          )}
        </div>
      </div>
    </>
  );
}

function Progress({
  step,
  onGo,
}: {
  step: number;
  onGo: (step: number) => void;
}) {
  return (
    <nav aria-label="Steps" className="mt-6">
      <ol className="grid grid-cols-5 gap-1.5 sm:gap-2">
        {STEPS.map((label, index) => {
          const done = index < step;
          return (
            <li key={label}>
              <button
                type="button"
                disabled={index >= step}
                aria-current={index === step ? "step" : undefined}
                onClick={() => onGo(index)}
                className={cn(
                  "flex min-h-11 w-full items-center gap-1.5 border-t-4 border-border pt-1 text-left text-sm text-muted-foreground",
                  index <= step && "border-teal text-ink",
                  index === step && "font-bold",
                  done && "cursor-pointer hover:underline",
                )}
              >
                {done && (
                  <Check className="size-4 shrink-0 text-teal" aria-hidden />
                )}
                <span className="max-sm:sr-only">{label}</span>
                <span className="font-mono sm:hidden" aria-hidden>
                  {index + 1}
                </span>
              </button>
            </li>
          );
        })}
      </ol>
      <p className="text-sm font-bold sm:hidden" aria-hidden>
        {STEPS[step]}
      </p>
    </nav>
  );
}
