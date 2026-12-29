import type { Metadata } from "next";

import { MyCases } from "@/components/cases/my-cases";
import { PageTitle } from "@/components/ui/basics";

export const metadata: Metadata = { title: "My recovery cases" };

export default function CasesPage() {
  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <PageTitle title="My recovery cases">
        The cases you saved in this browser. No other browser can open them.
        There is no account.
      </PageTitle>
      <MyCases />
    </div>
  );
}
