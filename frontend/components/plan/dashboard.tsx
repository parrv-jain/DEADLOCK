"use client";

import { Tabs } from "@base-ui/react/tabs";
import {
  CalendarRange,
  ClipboardCheck,
  History as HistoryIcon,
  ListTodo,
  Pencil,
  Printer,
  Scale,
  Workflow,
} from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useLayoutEffect, useRef, useState } from "react";

import { DeleteDialog } from "@/components/cases/delete-dialog";
import { ModeBanner } from "@/components/mode-banner";
import { Alternatives } from "@/components/plan/alternatives";
import { Board } from "@/components/plan/board";
import { ChangeSummary } from "@/components/plan/change-summary";
import { ChecklistView } from "@/components/plan/checklist";
import { History } from "@/components/plan/history";
import { NextStep } from "@/components/plan/next-step";
import { Overview } from "@/components/plan/overview";
import {
  OutdatedPlan,
  SaveDialog,
  SavedBar,
  SaveOffer,
} from "@/components/plan/save-case";
import { SavedHistory } from "@/components/plan/saved-history";
import { StepDialog } from "@/components/plan/step-dialogs";
import { Timeline } from "@/components/plan/timeline";
import {
  Simulation,
  UpdateDialog,
  UpdatePanel,
  type Update,
} from "@/components/plan/update-panel";
import { Loading, Notice, PageTitle, Problem } from "@/components/ui/basics";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import type { OnAction, OpenStep } from "@/lib/actions";
import { paths } from "@/lib/api/client";
import { date } from "@/lib/format";
import { useApi, useSession, useToday } from "@/lib/hooks";
import { INCIDENTS, OBJECTIVES } from "@/lib/labels";
import { titleFor } from "@/lib/saved";
import { sessionStore, type ReplanEvent, type Session } from "@/lib/session";
import { cn } from "@/lib/utils";
import { itemNames } from "@/lib/view";

const GraphPanel = dynamic(
  () => import("@/components/graph/graph-panel").then((m) => m.GraphPanel),
  { ssr: false, loading: () => <Loading>Drawing the graph…</Loading> },
);

const TABS = [
  ["actions", "Actions", ListTodo],
  ["checklist", "Checklist", ClipboardCheck],
  ["timeline", "Timeline", CalendarRange],
  ["graph", "Graph", Workflow],
  ["alternatives", "Alternatives", Scale],
  ["history", "History", HistoryIcon],
] as const;

export function Dashboard() {
  const { ready, session } = useSession();
  if (!ready) return <Loading>Opening your plan…</Loading>;
  return session ? <Plan session={session} /> : <NoPlan />;
}

export function NoPlan() {
  return (
    <div className="py-8">
      <PageTitle title="You have no plan yet">
        Answer a few questions, or load a demonstration to see how it works.
      </PageTitle>
      <div className="mt-6 flex flex-wrap gap-3">
        <Link href="/start" className={buttonVariants({ size: "lg" })}>
          Start my recovery
        </Link>
        <Link
          href="/demo"
          className={buttonVariants({ size: "lg", variant: "outline" })}
        >
          Explore a demo
        </Link>
        <Link
          href="/cases"
          className={buttonVariants({ size: "lg", variant: "outline" })}
        >
          Open a saved case
        </Link>
      </div>
    </div>
  );
}

function Plan({ session }: { session: Session }) {
  const router = useRouter();
  const { pending, problem, unchecked } = useSession();
  const { response, latest, scenario, incident, log, saved } = session;
  const scenarioId = response.case.scenario_id;
  const catalogue = useApi(paths.documents(scenarioId));
  const rules = useApi(paths.rules(scenarioId));
  const detail = useApi(scenarioId ? paths.scenario(scenarioId) : null);
  const [tab, setTab] = useState<string>("actions");
  const [step, setStep] = useState<OpenStep | null>(null);
  const [update, setUpdate] = useState<Update | null>(null);
  const [asking, setAsking] = useState<"reset" | "save" | "delete" | null>(
    null,
  );
  const today = useToday();
  const changes = useRef<HTMLElement>(null);
  const views = useRef<HTMLDivElement>(null);
  const seen = useRef(log.length);
  const busy = pending !== null;
  const nameOf = itemNames(response);
  const { result } = response;
  const dialogOpen = step !== null || update !== null || asking !== null;
  const outdated = saved !== null && !saved.gone && !saved.check.is_current;
  const unfinished =
    !outdated &&
    !saved?.gone &&
    ["time_limit", "failed"].includes(result.outcome);
  // With nothing in progress, day 0 is whenever the person starts.
  const { counted_from } = response;
  const isOld =
    today !== null &&
    counted_from !== null &&
    counted_from < today &&
    response.progress.length > 0 &&
    !outdated &&
    !saved?.gone;
  // Nothing can be reported while it could not be saved, or would refer to a wrong plan.
  const locked = busy || outdated || Boolean(saved?.gone);

  // The page stays mounted, but hidden, after leaving it. No dialog may outlive the visit.
  useLayoutEffect(
    () => () => {
      setStep(null);
      setUpdate(null);
      setAsking(null);
    },
    [],
  );

  // On every visit, because another tab may have changed the case.
  useEffect(() => void sessionStore.refreshSaved(), []);

  // Bring a new comparison into view, once the dialog has let go of the focus.
  useEffect(() => {
    if (log.length > seen.current) {
      const timer = setTimeout(() => {
        changes.current?.focus({ preventScroll: true });
        changes.current?.scrollIntoView({ block: "start" });
      }, 60);
      seen.current = log.length;
      return () => clearTimeout(timer);
    }
    seen.current = log.length;
  }, [log.length]);

  async function send(event: ReplanEvent, label: string) {
    if (await sessionStore.send(event, label)) {
      setStep(null);
      setUpdate(null);
      return;
    }
    // Trying again cannot help. The page itself says what can.
    const kind = sessionStore.getState().problem?.kind;
    if (kind === "conflict" || kind === "gone") {
      setStep(null);
      setUpdate(null);
    }
  }

  const act: OnAction = (action, route) => {
    sessionStore.dismissProblem();
    setStep({ action, route });
  };
  const remake = () => void sessionStore.remakePlan();

  /** Brings one application, or what is on hold, into view and moves the focus there. */
  function show(route?: string) {
    setTab("actions");
    const wanted = route ? CSS.escape(route) : null;
    setTimeout(() => {
      const target = views.current?.querySelector<HTMLElement>(
        wanted
          ? `[data-step="${wanted}"], [data-running="${wanted}"]`
          : "[data-lane=on-hold]",
      );
      target?.focus({ preventScroll: true });
      target?.scrollIntoView({ block: "start" });
    }, 60);
  }

  function ask(question: "reset" | "save" | "delete") {
    sessionStore.dismissProblem();
    setAsking(question);
  }

  async function save() {
    if (await sessionStore.saveCase()) setAsking(null);
  }

  async function remove(id: string) {
    if (await sessionStore.deleteSaved(id)) router.push("/cases");
  }

  function startAnother() {
    if (saved && !saved.gone) {
      sessionStore.reset(); // Everything is saved, so there is nothing to lose.
      router.push("/start");
    } else ask("reset");
  }

  function edit() {
    sessionStore.editAnswers();
    router.push("/start");
  }

  return (
    <div className="space-y-5">
      <ModeBanner mode={result.mode} scenario={scenario} />
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
          Your recovery plan
          {incident && (
            <span className="block text-lg font-normal text-muted-foreground">
              After: {INCIDENTS[incident].title.toLowerCase()}
            </span>
          )}
        </h1>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            onClick={edit}
            disabled={busy || Boolean(saved?.gone)}
          >
            <Pencil aria-hidden />
            Check my answers
          </Button>
          <Link
            href="/plan/print"
            className={buttonVariants({ variant: "outline" })}
          >
            <Printer aria-hidden />
            Print or save as PDF
          </Link>
          <Button variant="ghost" onClick={startAnother} disabled={busy}>
            {saved && !saved.gone ? "Start another case" : "Start over"}
          </Button>
        </div>
      </div>

      {saved ? (
        <SavedBar
          saved={saved}
          saving={pending}
          unchecked={unchecked}
          onRetry={() => void sessionStore.refreshSaved(true)}
          onDelete={() => ask("delete")}
          onKeep={sessionStore.keepInTab}
        />
      ) : (
        <SaveOffer busy={busy} onOpen={() => ask("save")} />
      )}
      {outdated && (
        <OutdatedPlan
          check={saved.check}
          titleOf={(route) =>
            [result.plan, ...result.alternatives]
              .flatMap((plan) => plan?.steps ?? [])
              .find((entry) => entry.route === route)?.title ?? route
          }
          busy={busy}
          onRemake={remake}
        />
      )}
      {unfinished && (
        <Notice
          tone="pending"
          title="The planner did not finish"
          action={
            <Button disabled={busy} onClick={remake}>
              Plan again
            </Button>
          }
        >
          Your answers are kept. You can try to plan them again.
        </Notice>
      )}
      {isOld && (
        <Notice
          tone="pending"
          title={`The days in this plan count from ${date(counted_from)}`}
          action={
            <Button disabled={busy} onClick={remake}>
              Count from today
            </Button>
          }
        >
          You have applications in progress, so less of them is left by now.
        </Notice>
      )}

      <p role="status" className={busy ? "font-semibold text-teal" : "sr-only"}>
        {busy ? `${pending}…` : latest ? `Done: ${latest.label}` : ""}
      </p>
      {problem && !dialogOpen && (
        <Problem
          problem={problem}
          note={
            problem.kind === "conflict"
              ? "Your last change was not saved. Load the newest version, then make it again if it is still needed."
              : problem.kind === "gone"
                ? undefined
                : "Your current plan is unchanged."
          }
          onReload={
            problem.kind === "conflict" && saved
              ? () => void sessionStore.openSaved(saved.id)
              : undefined
          }
          onDismiss={sessionStore.dismissProblem}
        />
      )}
      {latest && (
        <ChangeSummary
          ref={changes}
          latest={latest}
          headline={result.headline}
          deadlocks={result.analysis.deadlocks}
          nameOf={nameOf}
          goalsPlanned={result.plan?.goals.length ?? 0}
          onDismiss={sessionStore.dismissLatest}
        />
      )}

      <div className="grid gap-5 lg:grid-cols-[1fr_21rem]">
        <Overview response={response} />
        <NextStep
          response={response}
          nameOf={nameOf}
          busy={locked || !catalogue.data}
          onShow={show}
          onAnswer={() => setUpdate("answer")}
        />
      </div>

      {/* The graph needs the whole width. */}
      <div
        ref={views}
        className={cn(
          "grid items-start gap-6",
          tab !== "graph" && "lg:grid-cols-[1fr_21rem]",
        )}
      >
        <Tabs.Root
          value={tab}
          onValueChange={(value) => setTab(String(value))}
          className="min-w-0"
        >
          <Tabs.List
            aria-label="Views of your plan"
            className="z-20 mb-6 grid grid-cols-3 gap-1 rounded-xl border bg-card p-1 shadow-card md:sticky md:top-2 md:grid-cols-6"
          >
            {TABS.map(([value, label, Icon]) => (
              <Tabs.Tab
                key={value}
                value={value}
                className="flex min-h-11 cursor-pointer items-center justify-center gap-1.5 rounded-lg px-1.5 font-semibold text-muted-foreground transition-colors hover:bg-muted hover:text-ink data-active:bg-navy data-active:text-white data-active:hover:bg-navy data-active:hover:text-white max-sm:text-sm"
              >
                <Icon className="size-4 shrink-0 max-xl:hidden" aria-hidden />
                {label}
              </Tabs.Tab>
            ))}
          </Tabs.List>
          <Tabs.Panel value="actions">
            <Board
              response={response}
              rules={rules.data?.rules ?? []}
              nameOf={nameOf}
              busy={locked}
              onAction={act}
              onHave={(item) =>
                send(
                  { type: "item_found", item },
                  `Now available: ${nameOf(item)}`,
                )
              }
              onAnswer={() => setUpdate("answer")}
            />
          </Tabs.Panel>
          <Tabs.Panel value="checklist">
            <ChecklistView
              response={response}
              nameOf={nameOf}
              busy={locked}
              onAction={act}
              onAnswer={() => setUpdate("answer")}
              onPlanAgain={remake}
            />
          </Tabs.Panel>
          <Tabs.Panel value="timeline">
            {result.plan?.steps.length ? (
              <Timeline plan={result.plan} nameOf={nameOf} />
            ) : (
              <Notice title="There is no schedule yet">
                A timeline appears once at least one goal is within reach.
              </Notice>
            )}
          </Tabs.Panel>
          <Tabs.Panel value="graph">
            <GraphPanel
              key={`${saved?.version}:${log.length}`}
              response={response}
              rules={rules.data?.rules ?? []}
              nameOf={nameOf}
            />
          </Tabs.Panel>
          <Tabs.Panel value="alternatives">
            <Alternatives
              key={JSON.stringify(response.preferences)}
              response={response}
              nameOf={nameOf}
              busy={locked}
              onChange={(preferences) =>
                send(
                  { type: "preferences_changed", preferences },
                  `New preference: ${OBJECTIVES[preferences.objective].title}`,
                )
              }
            />
          </Tabs.Panel>
          <Tabs.Panel value="history">
            {saved && !saved.gone ? (
              <SavedHistory
                key={saved.id}
                saved={saved}
                current={response}
                past={response.history}
              />
            ) : (
              <History history={response.history} log={log} />
            )}
          </Tabs.Panel>
        </Tabs.Root>

        <aside
          aria-label="Update your plan"
          className={cn(
            "grid items-start gap-6 md:grid-cols-2",
            tab !== "graph" && "lg:grid-cols-1",
          )}
        >
          <UpdatePanel
            busy={locked || !catalogue.data}
            onOpen={(next) => {
              sessionStore.dismissProblem();
              setUpdate(next);
            }}
          />
          {detail.data && (
            <Simulation
              events={detail.data.suggested_events}
              response={response}
              busy={locked}
              onSend={send}
            />
          )}
          {catalogue.problem && (
            <Problem problem={catalogue.problem} onRetry={catalogue.retry} />
          )}
          {rules.problem && (
            <Problem
              problem={rules.problem}
              onRetry={rules.retry}
              note="Your plan is shown, but details of leads are missing."
            />
          )}
          {detail.problem && (
            <Problem problem={detail.problem} onRetry={detail.retry} />
          )}
        </aside>
      </div>

      {step && (
        <StepDialog
          open={step}
          response={response}
          nameOf={nameOf}
          pending={busy}
          problem={problem}
          onSend={send}
          onClose={() => setStep(null)}
        />
      )}
      {update && catalogue.data && (
        <UpdateDialog
          update={update}
          catalogue={catalogue.data}
          response={response}
          pending={busy}
          problem={problem}
          onSend={send}
          onClose={() => setUpdate(null)}
        />
      )}
      {asking === "save" && (
        <SaveDialog
          busy={busy}
          problem={problem}
          onSave={() => void save()}
          onClose={() => setAsking(null)}
        />
      )}
      {asking === "delete" && saved && (
        <DeleteDialog
          title={titleFor(scenario?.title ?? null, result.goals.map(nameOf))}
          busy={busy}
          problem={problem}
          onDelete={() => void remove(saved.id)}
          onClose={() => setAsking(null)}
        />
      )}
      <Dialog
        open={asking === "reset"}
        onClose={() => setAsking(null)}
        title="Start over?"
        description="This deletes your answers, your plan and its history from this browser tab. It cannot be undone."
      >
        <div className="flex flex-wrap gap-3">
          <Button
            variant="destructive"
            onClick={() => {
              sessionStore.reset();
              router.push("/start");
            }}
          >
            Delete and start over
          </Button>
          <Button variant="outline" onClick={() => setAsking(null)}>
            Keep my plan
          </Button>
        </div>
      </Dialog>
    </div>
  );
}
