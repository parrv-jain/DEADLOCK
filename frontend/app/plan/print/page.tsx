import type { Metadata } from "next";

import { PrintPage } from "@/components/plan/print-page";

/** Browsers offer the title as the name of the PDF file. */
export const metadata: Metadata = { title: "Recovery plan to print" };

export default function Page() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 print:max-w-none print:p-0">
      <PrintPage />
    </div>
  );
}
