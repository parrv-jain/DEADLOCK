import type { Metadata } from "next";

import { ExampleCases } from "@/components/example-cases";
import { ScenarioPicker } from "@/components/scenario-picker";
import { PageTitle } from "@/components/ui/basics";

export const metadata: Metadata = { title: "Interactive demo" };

export default function DemoPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
      <PageTitle title="Try it with a made-up case" kicker="Interactive demo">
        The people and rules are fictional, the planning is not. Load a case,
        check it, then refuse a route and watch the plan change.
      </PageTitle>
      <ScenarioPicker />
      <ExampleCases />
    </div>
  );
}
