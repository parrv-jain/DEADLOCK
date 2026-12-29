import type { Metadata } from "next";

import { Dashboard } from "@/components/plan/dashboard";

export const metadata: Metadata = { title: "Your recovery plan" };

export default function PlanPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <Dashboard />
    </div>
  );
}
