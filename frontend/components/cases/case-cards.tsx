import { FlaskConical } from "lucide-react";

import { Panel, Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import type { GoalState, SavedCaseSummary } from "@/lib/api/schema";
import { count } from "@/lib/format";
import { INCIDENTS } from "@/lib/labels";
import { CASE_STATUS, caseTitle, day, moment, progressText } from "@/lib/saved";

const GOALS: Record<GoalState, string> = {
  recovered: "recovered",
  planned: "in the plan",
  on_hold: "on hold",
  open: "not planned yet",
};

export function CaseCards({
  cases,
  openId,
  busy,
  onOpen,
  onDelete,
}: {
  cases: SavedCaseSummary[];
  /** The case that this tab already shows. */
  openId: string | null;
  busy: boolean;
  onOpen: (entry: SavedCaseSummary) => void;
  onDelete: (entry: SavedCaseSummary) => void;
}) {
  return (
    <ul className="space-y-4">
      {cases.map((entry) => {
        const title = caseTitle(entry);
        const status = CASE_STATUS[entry.status];
        const open = entry.id === openId ? "Back to this case" : "Continue";
        return (
          <li key={entry.id}>
            <Panel aria-label={title} data-case={entry.id}>
              <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
                <h2 className="min-w-0 text-xl font-bold">{title}</h2>
                <Status tone={status.tone}>{status.title}</Status>
              </div>
              {entry.mode === "demo" ? (
                <p className="mt-1 flex items-center gap-1.5 text-sm text-plum">
                  <FlaskConical className="size-4" aria-hidden />
                  Demonstration with fictional rules
                </p>
              ) : (
                entry.incident && (
                  <p className="text-muted-foreground">
                    After: {INCIDENTS[entry.incident].title.toLowerCase()}
                  </p>
                )
              )}
              <p className="mt-2 text-lg">{progressText(entry)}</p>
              <details className="mt-1">
                <summary className="min-h-8 cursor-pointer font-semibold text-teal">
                  {count(entry.goals.length, "goal")}
                </summary>
                <ul className="list-disc pl-5">
                  {entry.goals.map((goal) => (
                    <li key={goal.item}>
                      {goal.name}: {GOALS[goal.state]}
                    </li>
                  ))}
                </ul>
              </details>
              <p className="mt-2 text-sm text-muted-foreground">
                Saved on {day(entry.created_at)}. Last change{" "}
                {moment(entry.updated_at)}. Kept until {day(entry.expires_at)},
                and longer if you open it.
              </p>
              <div className="mt-4 flex flex-wrap gap-3">
                <Button
                  disabled={busy}
                  aria-label={`${open}: ${title}`}
                  onClick={() => onOpen(entry)}
                >
                  {open}
                </Button>
                <Button
                  variant="ghost"
                  disabled={busy}
                  aria-label={`Delete: ${title}`}
                  onClick={() => onDelete(entry)}
                >
                  Delete
                </Button>
              </div>
            </Panel>
          </li>
        );
      })}
    </ul>
  );
}
