"use client";

import { LoaderCircle } from "lucide-react";
import { useSyncExternalStore } from "react";

import { waker } from "@/lib/api/client";

/** Shown on every page while the planning service starts after a pause. See lib/api/wake.ts. */
export function StartingNotice() {
  const slow = useSyncExternalStore(waker.subscribe, waker.isSlow, () => false);
  return (
    <div role="status" className="print:hidden">
      {slow && (
        <p className="mx-auto flex max-w-7xl items-start gap-3 px-4 pt-4 sm:px-6">
          <LoaderCircle
            className="mt-0.5 size-5 shrink-0 animate-spin text-teal"
            aria-hidden
          />
          <span>
            <strong>The planning service is starting.</strong> After a quiet
            time this takes about a minute, sometimes longer. Please keep this
            page open. It continues by itself, and nothing you entered is lost.
          </span>
        </p>
      )}
    </div>
  );
}
