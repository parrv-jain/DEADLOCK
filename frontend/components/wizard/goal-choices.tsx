import type { ReactNode } from "react";

import { Choice } from "@/components/ui/choice";
import type { CatalogueItem } from "@/lib/api/schema";
import { itemIcon } from "@/lib/item-icon";

export function GoalChoices({
  goals,
  held,
  chosen,
  noteOf,
  onPick,
}: {
  goals: CatalogueItem[];
  held: string[];
  chosen: string[];
  noteOf?: (item: string) => ReactNode;
  onPick: (item: string) => void;
}) {
  return (
    <fieldset>
      <legend className="mb-3 text-lg text-muted-foreground">
        Choose all that you need. Anything required along the way is added to
        the plan by itself.
      </legend>
      <div className="grid gap-3 sm:grid-cols-2">
        {goals.map((item) => (
          <Choice
            key={item.id}
            type="checkbox"
            checked={chosen.includes(item.id)}
            disabled={held.includes(item.id)}
            onChange={() => onPick(item.id)}
            icon={itemIcon(item)}
            title={item.name}
            text={held.includes(item.id) ? "You have this." : item.description}
            aside={
              <>
                {noteOf?.(item.id)}
                {item.verified_routes === 0 && (
                  <span className="mt-1 block text-sm font-semibold text-amber">
                    Unverified leads only, no plan yet
                  </span>
                )}
              </>
            }
          />
        ))}
      </div>
    </fieldset>
  );
}
