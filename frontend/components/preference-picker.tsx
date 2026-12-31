"use client";

import {
  Footprints,
  IndianRupee,
  Scale,
  Timer,
  type LucideIcon,
} from "lucide-react";
import { useId } from "react";

import { Choice } from "@/components/ui/choice";
import type { BalanceWeights, Objective, Preferences } from "@/lib/api/schema";
import { OBJECTIVES } from "@/lib/labels";

const ICONS: Record<Objective, LucideIcon> = {
  fastest: Timer,
  cheapest: IndianRupee,
  fewest_visits: Footprints,
  balanced: Scale,
};

const WEIGHTS: { key: keyof BalanceWeights; label: string }[] = [
  { key: "time", label: "Time" },
  { key: "cost", label: "Cost" },
  { key: "visits", label: "Office visits" },
];

export function PreferencePicker({
  value,
  onChange,
}: {
  value: Preferences;
  onChange: (value: Preferences) => void;
}) {
  const name = useId();
  return (
    <fieldset>
      <legend className="sr-only">What matters most</legend>
      <div className="grid gap-3 sm:grid-cols-2">
        {(Object.keys(OBJECTIVES) as Objective[]).map((objective) => (
          <Choice
            key={objective}
            type="radio"
            name={name}
            checked={value.objective === objective}
            onChange={() => onChange({ ...value, objective })}
            icon={ICONS[objective]}
            title={OBJECTIVES[objective].title}
            text={OBJECTIVES[objective].text}
          />
        ))}
      </div>
      {value.objective === "balanced" && (
        <div className="mt-4 grid gap-4 rounded-lg border bg-card p-4 sm:grid-cols-3">
          {WEIGHTS.map(({ key, label }) => (
            <label key={key} className="block">
              <span className="flex justify-between font-bold">
                {label}
                <span className="font-mono">{value.weights[key]}</span>
              </span>
              <input
                type="range"
                min={0}
                max={5}
                value={value.weights[key]}
                onChange={(event) =>
                  onChange({
                    ...value,
                    weights: {
                      ...value.weights,
                      [key]: Number(event.target.value),
                    },
                  })
                }
                className="mt-2 h-6 w-full accent-teal"
              />
            </label>
          ))}
          <p className="text-sm text-muted-foreground sm:col-span-3">
            A higher number counts more. Zero means it does not matter.
          </p>
        </div>
      )}
    </fieldset>
  );
}
