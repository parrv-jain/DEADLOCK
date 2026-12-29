import type { Metadata } from "next";

import { ExampleCases } from "@/components/example-cases";
import { ScenarioPicker } from "@/components/scenario-picker";
import { PageTitle } from "@/components/ui/basics";

export const metadata: Metadata = { title: "Interactive demo" };

export default function DemoPage() {
  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <PageTitle title="Try it with a made-up case">
        The demonstrations use fictional rules, but the plans are really worked
        out by the planning service. Load a case, check it, then refuse a route
        and watch the plan change.
      </PageTitle>
      <ScenarioPicker />
      <ExampleCases />
    </div>
  );
}
