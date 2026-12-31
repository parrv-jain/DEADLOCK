import { Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Fold } from "@/components/ui/fold";
import { OfficialLinks } from "@/components/plan/official-links";
import type {
  Dataset,
  Guidance,
  UnavailableRoute,
  UnlockOptions,
} from "@/lib/api/schema";
import { list, question } from "@/lib/format";
import { GUIDANCE } from "@/lib/labels";
import type { NameOf } from "@/lib/view";

const METRICS: Record<string, string> = {
  fee: "the fee",
  duration: "how long it takes",
  visits: "how many visits it needs",
};

/** Why one goal is out of reach, and what to find out next. Never an instruction to apply. */
export function GuidanceCard({
  guidance,
  unlock,
  dataset,
  nameOf,
  reasonAbove = false,
  onPaper = false,
  busy = false,
  onAnswer,
  onPlanAgain,
}: {
  guidance: Guidance;
  unlock: UnlockOptions | null;
  dataset: Dataset;
  nameOf: NameOf;
  /** The explanation already stands above the cards. */
  reasonAbove?: boolean;
  onPaper?: boolean;
  busy?: boolean;
  onAnswer?: () => void;
  onPlanAgain?: () => void;
}) {
  const { kind, routes } = guidance;
  const { title, tone } = GUIDANCE[kind];
  return (
    <li
      data-blocked={guidance.item}
      className="rounded-xl border bg-card p-4 shadow-card sm:p-5 print:break-inside-avoid"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="text-xl font-bold">{guidance.item_name}</h3>
        <Status tone={tone}>{title}</Status>
      </div>
      {!reasonAbove && (
        <>
          <p className="mt-2">{guidance.explanation}</p>
          <NextSteps steps={guidance.next_steps} />
        </>
      )}
      {kind === "eligibility_unknown" && onAnswer && (
        <Button className="mt-3" size="sm" disabled={busy} onClick={onAnswer}>
          Answer now
        </Button>
      )}
      {kind === "planner_limit" && onPlanAgain && (
        <Button className="mt-3" size="sm" disabled={busy} onClick={onPlanAgain}>
          Plan again
        </Button>
      )}
      {unlock && unlock.sets.length > 0 && (
        <div className="mt-3">
          <p className="font-bold">
            {unlock.sets.length === 1
              ? "Having this would open a way"
              : "Having any one of these would open a way"}
          </p>
          <ul className="list-disc pl-5">
            {unlock.sets.map((set) => (
              <li key={set.join()}>{list(set.map(nameOf))}</li>
            ))}
          </ul>
        </div>
      )}
      {routes.length > 0 && (
        <Fold title={`Ways we looked at (${routes.length})`} expanded={onPaper}>
          <ul className="mt-1 divide-y">
            {routes.map((route) => (
              <Way
                key={`${route.item}${route.route}`}
                route={route}
                isOther={route.item !== guidance.item}
                dataset={dataset}
                onPaper={onPaper}
              />
            ))}
          </ul>
        </Fold>
      )}
    </li>
  );
}

/** Also shown on the card of a goal on hold. */
export function NextSteps({ steps }: { steps: string[] }) {
  if (!steps.length) return null;
  return (
    <div className="mt-3">
      <p className="font-bold">What to do next</p>
      <ul className="list-disc space-y-1 pl-5">
        {steps.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ul>
    </div>
  );
}

function Way({
  route,
  isOther,
  dataset,
  onPaper,
}: {
  route: UnavailableRoute;
  isOther: boolean;
  dataset: Dataset;
  onPaper: boolean;
}) {
  const unknown = route.unknown_values.map((name) => METRICS[name] ?? name);
  return (
    <li className="py-3">
      <p className="flex flex-wrap items-center gap-2 font-semibold">
        {route.title}
        {route.is_lead && (
          <span className="rounded-md border border-plum/30 bg-plum-soft px-2 py-0.5 text-sm text-plum">
            Unverified lead
          </span>
        )}
      </p>
      <p className="text-sm text-muted-foreground">
        {route.office}
        {isOther && `. For: ${route.item_name}`}
      </p>
      {route.why_not && <p>{question(route.why_not)}</p>}
      {unknown.length > 0 && (
        <p className="text-sm">
          The pages we read do not say {list(unknown, "or")}.
        </p>
      )}
      {route.open_questions.length > 0 && (
        <>
          <p className="mt-1 text-sm font-semibold">Still open</p>
          <ul className="list-disc pl-5 text-sm">
            {route.open_questions.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </>
      )}
      {route.links.length > 0 && (
        <OfficialLinks links={route.links} dataset={dataset} onPaper={onPaper} />
      )}
    </li>
  );
}
