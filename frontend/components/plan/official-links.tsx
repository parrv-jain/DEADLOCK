import { ExternalLink } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import type { Dataset, OfficialLink } from "@/lib/api/schema";
import { date } from "@/lib/format";
import { LINKS, PAGE_LINKS } from "@/lib/labels";

/** The official pages of one rule, each named for what it is. Fictional ones cannot be opened. */
export function OfficialLinks({
  links,
  dataset,
  onPaper = false,
}: {
  links: OfficialLink[];
  dataset: Dataset;
  /** Shows the address itself, because paper cannot be clicked. */
  onPaper?: boolean;
}) {
  if (!links.length) return <p>No official page is recorded.</p>;
  return (
    <ul className="mt-1 space-y-2">
      {links.map((link) => (
        <li key={`${link.kind}${link.url}`}>
          <span className="font-semibold">{LINKS[link.kind].title}: </span>
          {dataset === "synthetic" ? (
            `${link.title} (fictional, no page)`
          ) : (
            <a
              href={link.url}
              target="_blank"
              rel="noreferrer noopener"
              className="break-words text-teal underline"
            >
              {link.title}
              <ExternalLink className="ml-1 inline size-4 print:hidden" aria-hidden />
              <span className="sr-only"> (opens in a new tab)</span>
            </a>
          )}
          {onPaper && dataset === "official" && (
            <span className="block text-sm break-all">{link.url}</span>
          )}
          <span className="block text-sm text-muted-foreground">
            {[
              LINKS[link.kind].text,
              link.authority && `${link.authority}.`,
              link.is_lead
                ? "Belongs to an unverified lead."
                : link.checked_on && `Checked by a person on ${date(link.checked_on)}.`,
            ]
              .filter(Boolean)
              .join(" ")}
          </span>
        </li>
      ))}
    </ul>
  );
}

/** The one page to go to next, if the rule names one. */
export function ApplyLink({
  links,
  dataset,
}: {
  links: OfficialLink[];
  dataset: Dataset;
}) {
  const page = links.find((link) => link.kind !== "evidence");
  if (!page || page.kind === "evidence" || dataset === "synthetic") return null;
  return (
    <a
      href={page.url}
      target="_blank"
      rel="noreferrer noopener"
      className={buttonVariants({ variant: "outline" })}
    >
      {PAGE_LINKS[page.kind]}
      <ExternalLink aria-hidden />
      <span className="sr-only">(opens in a new tab)</span>
    </a>
  );
}
