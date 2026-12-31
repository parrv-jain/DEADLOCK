import type { Metadata } from "next";

import { RuleBrowser } from "@/components/rules/rule-browser";
import { PageTitle } from "@/components/ui/basics";

export const metadata: Metadata = { title: "Rules and sources" };

export default function RulesPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <PageTitle title="The rules behind the plans" kicker="Rules and sources">
        Every route the planner knows, with its official source, its status and
        what is still unclear. Only verified rules enter a plan.
      </PageTitle>
      <RuleBrowser />
    </div>
  );
}
