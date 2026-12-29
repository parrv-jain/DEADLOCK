import { Status } from "@/components/ui/basics";
import type { Preparation, PreparationGroup } from "@/lib/api/schema";
import { question } from "@/lib/format";
import { ANSWERS, OPTION_STATES } from "@/lib/labels";

/** What to have ready. Every group is needed. Within a group, any of the options will do. */
export function PreparationList({ preparation }: { preparation: Preparation }) {
  const { groups, conditions, one_item_per_group } = preparation;
  return (
    <div className="mt-1 space-y-4" data-preparation>
      {groups.length ? (
        <ol className="space-y-3">
          {groups.map((group, index) => (
            <li key={index}>
              <p className="font-bold">
                {group.purpose ?? `Requirement ${index + 1}`}
                <span className="font-normal text-muted-foreground">
                  {" "}
                  ({howMany(group)})
                </span>
              </p>
              <ul className="mt-1 space-y-1">
                {group.options.map((option) => {
                  const state = OPTION_STATES[option.state];
                  return (
                    <li
                      key={option.item}
                      className="flex flex-wrap items-center gap-x-2 gap-y-1"
                    >
                      <span className={option.chosen ? "font-semibold" : ""}>
                        {option.name}
                      </span>
                      <Status tone={state.tone}>
                        {option.state === "planned" && option.step
                          ? `From step ${option.step}`
                          : option.state === "in_progress" && option.step
                            ? `${state.title} (step ${option.step})`
                            : state.title}
                      </Status>
                      {group.options.length > 1 && (
                        <span className="text-sm text-muted-foreground">
                          {option.chosen ? "the plan uses this" : "also accepted"}
                        </span>
                      )}
                    </li>
                  );
                })}
              </ul>
            </li>
          ))}
        </ol>
      ) : (
        <p>Nothing. You can apply without any document.</p>
      )}
      {one_item_per_group && groups.length > 1 && (
        <p className="text-sm">One document cannot be used for two of these.</p>
      )}
      {conditions.length > 0 && (
        <div>
          <p className="font-bold">Who it is for</p>
          <ul className="list-disc pl-5">
            {conditions.map((condition) => (
              <li key={`${condition.fact}${condition.description}`}>
                {question(condition.description)} (
                {ANSWERS[condition.answer].toLowerCase()})
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function howMany({ at_least, options, still_needed }: PreparationGroup): string {
  const rule =
    options.length === 1
      ? "needed"
      : options.length === at_least
        ? `all ${at_least} are needed`
        : `any ${at_least} of ${options.length}`;
  return still_needed ? `${rule}, ${still_needed} still to get` : `${rule}, ready`;
}
