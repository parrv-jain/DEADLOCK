import type { Metadata } from "next";

import { Wizard } from "@/components/wizard/wizard";

export const metadata: Metadata = { title: "Start your recovery" };

export default function StartPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <Wizard />
    </div>
  );
}
