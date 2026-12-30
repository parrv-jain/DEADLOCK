import { ExternalLink } from "lucide-react";

import type { Dataset, Source } from "@/lib/api/schema";
import { date, list } from "@/lib/format";
import { SUPPORTS } from "@/lib/labels";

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
          {(source.authority || source.section) && (
            <p className="text-sm">
              {[source.authority, source.section].filter(Boolean).join(". ")}
            </p>
          )}
          <blockquote className="mt-1 text-muted-foreground">
            “{source.wording}”
          </blockquote>
          <p className="text-sm text-muted-foreground">
            {[
              source.supports.length > 0 &&
                `Evidence for ${list(source.supports.map((part) => SUPPORTS[part]))}`,
              source.published_on && `Published on ${date(source.published_on)}`,
              source.accessed_on && `Read on ${date(source.accessed_on)}`,
              source.checked_on
                ? `Checked by a person on ${date(source.checked_on)}`
                : "Not checked by a person yet",
            ]
              .filter(Boolean)
              .join(". ")}
          </p>
        </li>
      ))}
    </ul>
  );
}
