"use client";

import { ArrowLeft, Check } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { DescribeForm } from "@/components/describe/describe-form";
import { MethodPicker } from "@/components/describe/method-picker";
import { ReviewPanel } from "@/components/describe/review-panel";
import { ModeBanner } from "@/components/mode-banner";
import { Loading, Notice, Problem } from "@/components/ui/basics";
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
import { EXAMPLES } from "@/lib/review";
import { sessionStore, type Draft } from "@/lib/session";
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
  const { ready, draft, pending, problem, description, reading } = useSession();
  const scenarioId = draft.case.scenario_id;
  const catalogue = useApi(ready ? paths.documents(scenarioId) : null);
  const ai = useApi(ready ? paths.aiStatus() : null);
  const [shown, setShown] = useState<string | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const step = draft.step;
  const place = reading ? "review" : `step ${step}`;
  const before = useRef(place);

  // Tell screen readers and keyboard users that the page has changed.
  useEffect(() => {
    if (before.current !== place) heading.current?.focus();
    before.current = place;
  }, [place]);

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

  async function reload(id: string) {
    if (await sessionStore.openSaved(id)) router.push("/plan");
  }

  const demonstrationOnly =
    ai.data !== null &&
    ai.data.available &&
    !ai.data.real_cases &&
    scenarioId === null;
  const available = ai.data
    ? ai.data.available && !demonstrationOnly
    : ai.problem
      ? false
      : null;
  const method = available === false ? "manual" : draft.method;
  const describing = step === 0 && !reading && method === "describe";
  const enterManually = () => {
    sessionStore.stopReading();
    sessionStore.discardReading();
    update((current) => ({ ...current, method: "manual" }));
  };

  const View = VIEWS[step];
  const last = step === STEPS.length - 1;
  const data = catalogue.data;
  return (
    <>
      <ModeBanner mode={draft.case.mode} scenario={draft.scenario} />
      {draft.editing && (
        <EditingNotice
          gone={draft.editing.gone}
          busy={pending !== null}
          onCancel={() => {
            sessionStore.cancelEditing();
            router.push("/plan");
          }}
        />
      )}
      <Progress step={step} onGo={goTo} />
      <h1
        ref={heading}
        tabIndex={-1}
        className="mt-6 text-3xl font-bold tracking-tight outline-none sm:text-4xl"
      >
        {reading ? "Check what we understood" : TITLES[step]}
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
        ) : reading ? (
          <ReviewPanel
            found={reading.extraction}
            review={reading.review}
            current={draft.case}
            catalogue={data}
            onChange={sessionStore.changeReview}
            onAccept={sessionStore.acceptReading}
            onBack={sessionStore.discardReading}
            onManual={enterManually}
          />
        ) : (
          <div className="space-y-8">
            {step === 0 && (
              <MethodPicker
                method={method}
                help={{
                  available,
                  demonstrationOnly,
                  onRetry: ai.problem ? ai.retry : undefined,
                }}
                onPick={(picked) =>
                  picked === "manual"
                    ? enterManually()
                    : update((current) => ({ ...current, method: picked }))
                }
              />
            )}
            {describing && ai.data ? (
              <DescribeForm
                text={description}
                status={ai.data}
                fictional={scenarioId !== null}
                examples={exampleSet(scenarioId)}
                busy={pending !== null}
                problem={problem}
                onChange={sessionStore.setDescription}
                onSend={sessionStore.readDescription}
                onStop={sessionStore.stopReading}
                onManual={enterManually}
              />
            ) : (
              (step > 0 || method === "manual") && (
                <View
                  {...({
                    draft,
                    catalogue: data,
                    update,
                    goTo,
                  } satisfies StepProps)}
                />
              )
            )}
          </div>
        )}
      </div>

      <div className="mt-8 space-y-4">
        {shown && (
          <p role="alert" className="font-bold text-red">
            {shown}
          </p>
        )}
        {problem && !describing && (
          <Problem
            problem={problem}
            note={
              problem.kind === "conflict"
                ? "Your answers here are not saved. Loading the newest version replaces them."
                : problem.kind === "gone"
                  ? "Your answers are still here, in this tab."
                  : "Nothing is lost. You can try again."
            }
            onReload={
              problem.kind === "conflict" && draft.editing
                ? () => void reload(draft.editing!.id)
                : undefined
            }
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
          {!reading && (step > 0 || method === "manual") && (
            <Button
              size="lg"
              onClick={next}
              disabled={!data || pending !== null}
            >
              {pending
                ? `${pending}…`
                : last
                  ? draft.editing && !draft.editing.gone
                    ? "This is right, save and plan again"
                    : "This is right, make my plan"
                  : "Continue"}
            </Button>
          )}
          {draft.scenario ? (
            <Button
              variant="link"
              size="lg"
              disabled={pending !== null}
              onClick={sessionStore.startOwnCase}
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

function EditingNotice({
  gone,
  busy,
  onCancel,
}: {
  gone: boolean;
  busy: boolean;
  onCancel: () => void;
}) {
  return (
    <div className="mt-4">
      <Notice
        tone="pending"
        title={
          gone
            ? "The saved case can no longer be opened"
            : "You are changing a saved case"
        }
        action={
          !gone && (
            <Button
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={onCancel}
            >
              Leave it as it was
            </Button>
          )
        }
      >
        {gone
          ? "If you go on, you get a plan in this tab only. You can save it again as a new case."
          : "Nothing is changed until you confirm at the last step. Your earlier plans stay in the history."}
      </Notice>
    </div>
  );
}

/** Only the flood has invented stories written for it. */
function exampleSet(scenarioId: string | null) {
  if (scenarioId === null) return EXAMPLES.real;
  return scenarioId === "flood" ? EXAMPLES.flood : null;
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
      <ol className="grid grid-cols-5 gap-1.5 rounded-xl border bg-card p-2 shadow-card sm:gap-2">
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
                  "flex min-h-11 w-full items-center justify-center gap-2 rounded-lg px-2 text-left text-sm text-muted-foreground sm:justify-start",
                  index <= step && "text-ink",
                  index === step && "bg-teal-soft font-bold",
                  done && "cursor-pointer hover:bg-muted",
                )}
              >
                <span
                  aria-hidden
                  className={cn(
                    "grid size-7 shrink-0 place-items-center rounded-full border font-semibold",
                    index <= step && "border-teal bg-teal text-white",
                  )}
                >
                  {done ? <Check className="size-4" /> : index + 1}
                </span>
                <span className="max-md:sr-only">{label}</span>
              </button>
            </li>
          );
        })}
      </ol>
      <p className="mt-2 text-sm font-bold md:hidden" aria-hidden>
        Step {step + 1} of {STEPS.length}: {STEPS[step]}
      </p>
    </nav>
  );
}
