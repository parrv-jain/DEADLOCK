import { CircleCheck, Circle, ExternalLink } from "lucide-react";

import { RuleDetails } from "@/components/rules/rule-details";
import { Status } from "@/components/ui/basics";
import { buttonVariants } from "@/components/ui/button";
import { Fold } from "@/components/ui/fold";
import type { Dataset, RuleInfo } from "@/lib/api/schema";
import { count, list } from "@/lib/format";
import { PAGE_LINKS, RULE_STATUS } from "@/lib/labels";
import { durationText, feeText, visitsText } from "@/lib/rules";
import type { NameOf } from "@/lib/view";

/** A way that nobody has confirmed: what its official page asks for, and where to check it. */
export function LeadCard({
  rule,
  held,
  dataset,
  nameOf,
}: {
  rule: RuleInfo;
  /** What the person said they have. Marked, so that they can see what to ask about. */
  held: string[];
  dataset: Dataset;
  nameOf: NameOf;
}) {
  const unclear =
    rule.open_questions.length + rule.review_notes.length + rule.conflicts.length;
  return (
    <li className="rounded-lg border bg-card p-4" data-lead={rule.id}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h5 className="min-w-0 flex-1 basis-60 font-bold">{rule.title}</h5>
        <Status tone={rule.status === "review_ready" ? "neutral" : "pending"}>
          {RULE_STATUS[rule.status]}
        </Status>
      </div>
      <p className="text-sm text-muted-foreground">{rule.office}</p>
      <p className="mt-2 text-sm">
        {[feeText(rule.fee), durationText(rule.duration), visitsText(rule.visits)].join(
          " · ",
        )}
      </p>
      <p className="mt-3 text-sm font-semibold">What the page asks for</p>
      {rule.requires.length ? (
        <ul className="mt-1 space-y-1">
          {rule.requires.map((group, index) => {
            const have = group.items.filter((item) => held.includes(item));
            const enough = have.length >= group.at_least;
            const Icon = enough ? CircleCheck : Circle;
            return (
              <li key={index} className="flex items-start gap-2">
                <Icon
                  aria-hidden
                  className={`mt-1 size-4 shrink-0 ${enough ? "text-teal" : "text-input"}`}
                />
                <span className="min-w-0">
                  {group.purpose ?? `Requirement ${index + 1}`}
                  <span className="block text-sm text-muted-foreground">
                    {enough
                      ? `You have: ${list(have.map(nameOf))}`
                      : `${group.at_least > 1 ? `Any ${group.at_least} of: ` : ""}${list(group.items.map(nameOf), "or")}`}
                  </span>
                </span>
              </li>
            );
          })}
        </ul>
      ) : (
        <p>No document.</p>
      )}
      <Fold
        title={unclear ? `Details, and ${count(unclear, "point")} to check` : "Details"}
      >
        <div className="mt-3 border-t pt-3">
          <RuleDetails rule={rule} nameOf={nameOf} />
        </div>
      </Fold>
      {rule.application_url && dataset === "official" && (
        <a
          href={rule.application_url}
          target="_blank"
          rel="noreferrer noopener"
          className={buttonVariants({ variant: "outline", className: "mt-3" })}
        >
          {rule.application_page
            ? PAGE_LINKS[rule.application_page]
            : "Open the official page"}
          <ExternalLink aria-hidden />
          <span className="sr-only">
            for {rule.title} (opens in a new tab)
          </span>
        </a>
      )}
    </li>
  );
}
