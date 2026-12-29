import { Panel } from "@/components/ui/basics";
import type { Plan, PlanStep } from "@/lib/api/schema";
import { count, list } from "@/lib/format";
import {
  alongside,
  endText,
  startText,
  stepNumbers,
  type NameOf,
} from "@/lib/view";

const TICK_SIZES = [1, 2, 5, 10, 15, 30, 60, 90, 180, 365];

export function ticks(total: number): number[] {
  const size =
    TICK_SIZES.find((candidate) => total / candidate <= 6) ??
    Math.ceil(total / 6);
  return Array.from({ length: Math.floor(total / size) + 1 }, (_, i) => i * size);
}

/** A result that comes at once has no length, so it gets a mark of its own instead of a bar. */
const DIAMOND = "size-4 rotate-45 rounded-[3px]";

const RUNNING = "border-2 border-dashed border-amber bg-amber-soft";

function lookOf(step: PlanStep): string {
  if (step.progress) return RUNNING;
  return step.bucket === "do_now"
    ? "bg-teal"
    : "border-2 border-teal bg-teal-soft";
}

/** The backend's schedule, drawn to scale. */
export function Timeline({ plan, nameOf }: { plan: Plan; nameOf: NameOf }) {
  const elapsed = plan.totals.elapsed_days;
  const total = Math.max(elapsed, 1); // Only for the scale. The text says how long it takes.
  const share = (days: number) => `${(days / total) * 100}%`;
  const names = new Map(
    plan.steps.map((step) => [step.route, nameOf(step.obtains)]),
  );
  const parallel = plan.stages.some((stage) => stage.routes.length > 1);
  const sum = plan.processing_days;
  const immediate = plan.steps.some((step) => step.is_immediate);
  const running = plan.steps.some((step) => step.progress);
  const open = plan.open_ended.length > 0;
  return (
    <Panel aria-labelledby="timeline">
      <h2 id="timeline" className="text-2xl font-bold">
        {open
          ? elapsed
            ? `At least ${count(elapsed, "day")} from today`
            : "The end is not known yet"
          : elapsed
            ? `${count(elapsed, "day")} from start to finish`
            : "All on the same day, from start to finish"}
      </h2>
      <p className="mt-1 max-w-3xl text-muted-foreground">
        {open &&
          "Nobody knows how much longer an application in progress takes. Every date after it is only the earliest one possible. "}
        {running && "Of applications in progress, only what is left is shown. "}
        {sum > elapsed
          ? `The applications take ${count(sum, "day")} in total. Some of them run at the same time.`
          : parallel
            ? "Some applications can be done at the same time."
            : plan.steps.length > 1 &&
              "Each application waits for the one before it."}{" "}
        {plan.estimated.includes("elapsed_days") &&
          "These are estimates, not promised dates. "}
        Weekends, holidays and appointments are not included.
        {immediate &&
          " Some results come at once: on the same day, though not always within minutes. Steps of one day are listed in the order to do them."}
      </p>
      <div className="mt-6 flex flex-wrap gap-x-4 gap-y-2 text-sm" aria-hidden>
        <span className="flex items-center gap-2">
          <span className="h-3 w-6 rounded-sm bg-teal" /> Do now
        </span>
        <span className="flex items-center gap-2">
          <span className="h-3 w-6 rounded-sm border-2 border-teal bg-teal-soft" />{" "}
          Do next
        </span>
        {running && (
          <span className="flex items-center gap-2">
            <span className={`h-3 w-6 rounded-sm ${RUNNING}`} /> In progress
          </span>
        )}
        {immediate && (
          <span className="flex items-center gap-2">
            <span className={`${DIAMOND} border-2 border-teal bg-teal-soft`} />{" "}
            Result at once
          </span>
        )}
      </div>
      <div className="mt-3 md:grid md:grid-cols-[17rem_1fr] md:gap-x-5">
        <div className="max-md:hidden" />
        <div className="relative h-6 text-sm text-muted-foreground" aria-hidden>
          {ticks(elapsed).map((day) => (
            <span
              key={day}
              className={`absolute font-mono ${day === 0 ? "" : "-translate-x-1/2"} ${day / total > 0.96 ? "-translate-x-full" : ""}`}
              style={{ left: share(day) }}
            >
              {day === 0 ? "Day 0" : day}
            </span>
          ))}
        </div>
      </div>
      <ol>
        {plan.steps.map((step) => {
          const after = step.after.flatMap((route) => names.get(route) ?? []);
          const plain = !step.progress && !step.dates_open;
          const when = `${startText(step)}${step.is_immediate || !plain ? ", " : " "}${endText(step)}`;
          const others = alongside(step, plan);
          const look = lookOf(step);
          return (
            <li
              key={step.route}
              className="border-t py-3 md:grid md:grid-cols-[17rem_1fr] md:items-center md:gap-x-5"
            >
              <div>
                <p className="font-bold">
                  <span className="font-mono text-teal">{step.number}</span>{" "}
                  {nameOf(step.obtains)}
                </p>
                <p className="text-sm">
                  {when}
                  {!step.is_immediate &&
                    plain &&
                    `, ${step.duration_basis === "estimate" ? "about " : ""}${count(step.duration_days, "day")}`}
                </p>
                <p className="text-sm text-muted-foreground">
                  {after.length ? `After: ${list(after)}` : "Needs no other step"}
                  {others.length > 0 &&
                    `. At the same time as ${stepNumbers(others, plan)}`}
                </p>
              </div>
              <div
                className="relative mt-2 h-8 md:mt-0"
                title={`${step.title}: ${when}`}
                aria-hidden
              >
                {ticks(elapsed).map((day) => (
                  <span
                    key={day}
                    className="absolute inset-y-0 border-l"
                    style={{ left: share(day) }}
                  />
                ))}
                {step.progress?.days_left === null ? (
                  <span
                    data-mark="open"
                    className={`absolute top-1 h-6 w-full rounded-sm [mask-image:linear-gradient(to_right,black,transparent)] ${look}`}
                  />
                ) : step.is_immediate ? (
                  <span
                    data-mark="at-once"
                    className={`absolute top-2 ${DIAMOND} ${look}`}
                    style={{
                      left: `clamp(0.25rem, calc(${share(step.start_day)} - 0.5rem), calc(100% - 1.25rem))`,
                    }}
                  />
                ) : (
                  <span
                    data-mark="days"
                    className={`absolute top-1 h-6 min-w-1.5 rounded-sm ${look}`}
                    style={{
                      left: share(step.start_day),
                      width: share(step.duration_days),
                    }}
                  />
                )}
              </div>
            </li>
          );
        })}
      </ol>
    </Panel>
  );
}
