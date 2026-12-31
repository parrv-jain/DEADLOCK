import { routeText } from "@/components/plan/on-hold";
import type { PlanResponse } from "@/lib/api/schema";
import { list } from "@/lib/format";
import { ITEM_STATUS } from "@/lib/labels";
import type { NameOf } from "@/lib/view";

/** Everything the drawing shows, in words: each document, the ways to it, and what they need. */
export function DependencyList({
  response,
  nameOf,
}: {
  response: PlanResponse;
  nameOf: NameOf;
}) {
  const { analysis, goals } = response.result;
  const stuck = new Set(analysis.deadlocks.flatMap((loop) => loop.items));
  const items = analysis.items
    .filter((item) => item.routes.length > 0 || goals.includes(item.id))
    // Goals first. The sort keeps the backend's order within both parts.
    .sort((a, b) => Number(goals.includes(b.id)) - Number(goals.includes(a.id)));
  return (
    <ul className="mt-3 divide-y" data-dependencies>
      {items.map((item) => (
        <li key={item.id} className="py-3">
          <p className="font-bold">
            {item.name}
            <span className="font-normal text-muted-foreground">
              {goals.includes(item.id) && ", your goal"}.{" "}
              {stuck.has(item.id)
                ? "In a genuine deadlock"
                : ITEM_STATUS[item.status]}
              .
            </span>
          </p>
          <ul className="mt-1 list-disc space-y-1 pl-5">
            {analysis.routes
              .filter((route) => route.obtains === item.id)
              .map((route) => (
                <li key={route.id}>
                  <span className="font-semibold">{route.title}.</span>{" "}
                  {route.groups.length
                    ? `Needs ${list(
                        route.groups.map((group) =>
                          group.options.length > 1
                            ? `${group.at_least} of (${list(group.options.map(nameOf), "or")})`
                            : list(group.options.map(nameOf)),
                        ),
                      )}.`
                    : "Needs no document."}{" "}
                  <span className="text-muted-foreground">
                    {routeText(route, nameOf)}.
                  </span>
                </li>
              ))}
          </ul>
        </li>
      ))}
    </ul>
  );
}
