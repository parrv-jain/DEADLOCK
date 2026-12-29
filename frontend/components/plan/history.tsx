import { Panel } from "@/components/ui/basics";
import type { HistorySummary, PastValue } from "@/lib/api/schema";
import { count, rupees } from "@/lib/format";
import type { LogEntry } from "@/lib/session";

export function History({
  history,
  log,
}: {
  history: HistorySummary;
  log: LogEntry[];
}) {
  return (
    <div className="grid items-start gap-6 lg:grid-cols-2">
      <Panel aria-labelledby="log">
        <h2 id="log" className="text-xl font-bold">
          How your plan changed
        </h2>
        <ol className="mt-3 divide-y" reversed>
          {[...log].reverse().map((entry, index) => (
            <li key={log.length - index} className="py-3">
              <p className="font-bold">{entry.label}</p>
              <p>{entry.headline}</p>
              {entry.notes.length > 0 && (
                <ul className="mt-1 list-disc pl-5 text-sm text-muted-foreground">
                  {entry.notes.map((note) => (
                    <li key={note}>{note}</li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ol>
      </Panel>
      <PastWork history={history} />
    </div>
  );
}

/** What the user has already done and paid. Never part of what remains. */
export function PastWork({ history }: { history: HistorySummary }) {
  return (
      <Panel aria-labelledby="done">
        <h2 id="done" className="text-xl font-bold">
          Applications behind you
        </h2>
        {history.applications.length === 0 ? (
          <p className="mt-3 text-muted-foreground">None yet.</p>
        ) : (
          <>
            <ul className="mt-3 divide-y">
              {history.applications.map((past) => (
                <li key={past.route} className="py-3">
                  <p className="font-bold">
                    {past.title}:{" "}
                    {past.result === "refused" ? "refused" : "recovered"}
                  </p>
                  <p className="text-sm text-muted-foreground">
                    {value(past.days, (days) => count(days, "day"), "days")},{" "}
                    {value(past.paid_paise, rupees, "fee")},{" "}
                    {value(past.visits, (n) => count(n, "visit"), "visits")}
                  </p>
                </li>
              ))}
            </ul>
            <p className="border-t pt-3">
              Total: {rupees(history.paid_paise)},{" "}
              {count(history.visits, "visit")}
              {history.has_unknown_values && ", plus unknown amounts"}
            </p>
          </>
        )}
      </Panel>
  );
}

function value(
  past: PastValue,
  format: (value: number) => string,
  name: string,
): string {
  if (past.value === null) return `${name} unknown`;
  return past.basis === "from_rule"
    ? `${format(past.value)} (from the rule)`
    : format(past.value);
}
