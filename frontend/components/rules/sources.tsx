import { ExternalLink } from "lucide-react";

import type { Dataset, Source } from "@/lib/api/schema";
import { date } from "@/lib/format";

/** Fictional sources have no page to open, so they are shown without a link. */
export function Sources({
  sources,
  dataset,
}: {
  sources: Source[];
  dataset: Dataset;
}) {
  if (!sources.length) return <p>No source is recorded.</p>;
  return (
    <ul className="space-y-3">
      {sources.map((source) => (
        <li key={`${source.url}${source.wording}`}>
          {dataset === "synthetic" ? (
            <p className="font-semibold">{source.title} (fictional, no page)</p>
          ) : (
            <a
              href={source.url}
              target="_blank"
              rel="noreferrer noopener"
              className="inline-flex items-baseline gap-1.5 font-semibold break-words text-teal underline"
            >
              {source.title}
              <ExternalLink className="size-4 shrink-0 self-center" aria-hidden />
              <span className="sr-only">(opens in a new tab)</span>
            </a>
          )}
          <blockquote className="mt-1 text-muted-foreground">
            “{source.wording}”
          </blockquote>
          <p className="text-sm text-muted-foreground">
            {source.checked_on
              ? `Checked on ${date(source.checked_on)}`
              : "Not checked by a person yet"}
          </p>
        </li>
      ))}
    </ul>
  );
}
