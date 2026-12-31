import { ArrowRight, FlaskConical, FolderOpen, Trash2 } from "lucide-react";

import { IconTile, Panel, Status } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import type { GoalState, SavedCaseSummary } from "@/lib/api/schema";
import { count } from "@/lib/format";
import { INCIDENT_ICONS } from "@/lib/incident-icon";
import { INCIDENTS } from "@/lib/labels";
import { CASE_STATUS, caseTitle, day, moment, progressText } from "@/lib/saved";
import { cn } from "@/lib/utils";

const GOALS: Record<GoalState, string> = {
  recovered: "recovered",
  planned: "in the plan",
  on_hold: "on hold",
  open: "not planned yet",
};

/** One part per goal. The words beside it say the same. */
const PART: Record<GoalState, string> = {
  recovered: "bg-teal",
  planned: "bg-mint",
  on_hold: "bg-red",
  open: "bg-border",
};
const ORDER: GoalState[] = ["recovered", "planned", "on_hold", "open"];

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
    <ul className="grid items-start gap-5 md:grid-cols-2">
      {cases.map((entry) => {
        const title = caseTitle(entry);
        const status = CASE_STATUS[entry.status];
        const open = entry.id === openId ? "Back to this case" : "Continue";
        return (
          <li key={entry.id}>
            <Panel aria-label={title} data-case={entry.id}>
              <div className="flex items-start gap-3">
                <IconTile
                  tone={entry.mode === "demo" ? "plum" : "teal"}
                  icon={
                    entry.mode === "demo"
                      ? FlaskConical
                      : entry.incident
                        ? INCIDENT_ICONS[entry.incident]
                        : FolderOpen
                  }
                />
                <div className="min-w-0 space-y-1">
                  <h2 className="text-xl font-bold">{title}</h2>
                  <Status tone={status.tone}>{status.title}</Status>
                </div>
              </div>
              {entry.mode === "demo" ? (
                <p className="mt-3 text-sm font-semibold text-plum">
                  Demonstration with fictional rules
                </p>
              ) : (
                entry.incident && (
                  <p className="mt-3 text-muted-foreground">
                    After: {INCIDENTS[entry.incident].title.toLowerCase()}
                  </p>
                )
              )}
              <div aria-hidden className="mt-3 flex h-2 gap-1">
                {[...entry.goals]
                  .sort((a, b) => ORDER.indexOf(a.state) - ORDER.indexOf(b.state))
                  .map((goal) => (
                    <span
                      key={goal.item}
                      className={cn("flex-1 rounded-full", PART[goal.state])}
                    />
                  ))}
              </div>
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
                  <ArrowRight aria-hidden />
                </Button>
                <Button
                  variant="ghost"
                  disabled={busy}
                  aria-label={`Delete: ${title}`}
                  onClick={() => onDelete(entry)}
                >
                  <Trash2 aria-hidden />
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
