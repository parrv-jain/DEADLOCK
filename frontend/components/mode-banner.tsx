import { FlaskConical, TriangleAlert } from "lucide-react";

import type { Mode } from "@/lib/api/schema";
import type { ScenarioRef } from "@/lib/session";

/** Shown wherever rules or plans appear, so that fiction is never taken for fact. */
export function ModeBanner({
  mode,
  scenario,
}: {
  mode: Mode;
  scenario: ScenarioRef | null;
}) {
  return mode === "demo" ? (
    <p className="flex items-start gap-2 rounded-lg border border-plum/30 bg-plum-soft px-4 py-3 text-plum">
      <FlaskConical className="mt-0.5 size-5 shrink-0" aria-hidden />
      <span>
        <strong>Demonstration{scenario && `: ${scenario.title}`}.</strong>{" "}
        <span className="text-ink">
          The rules are fictional. Do not use them for a real application.
        </span>
      </span>
    </p>
  ) : (
    <p className="flex items-start gap-2 rounded-lg border border-amber/30 bg-amber-soft px-4 py-3 text-amber">
      <TriangleAlert className="mt-0.5 size-5 shrink-0" aria-hidden />
      <span>
        <strong>Real rules, coverage not complete.</strong>{" "}
        <span className="text-ink">
          Only rules checked by a person enter a plan. Where none exists, you get
          unverified leads to confirm with the office.
        </span>
      </span>
    </p>
  );
}
