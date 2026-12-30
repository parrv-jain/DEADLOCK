"use client";

import { Dialog as Base } from "@base-ui/react/dialog";
import { X } from "lucide-react";
import type { ReactNode } from "react";

/** A modal with a title. Focus is trapped inside and returned afterwards. */
export function Dialog({
  open,
  onClose,
  title,
  description,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: ReactNode;
  children: ReactNode;
}) {
  return (
    <Base.Root open={open} onOpenChange={(next) => !next && onClose()}>
      <Base.Portal>
        <Base.Backdrop className="fixed inset-0 z-40 bg-ink/45 transition-opacity data-ending-style:opacity-0 data-starting-style:opacity-0" />
        <Base.Popup className="fixed inset-x-3 top-1/2 z-50 mx-auto max-h-[88dvh] max-w-lg -translate-y-1/2 overflow-y-auto rounded-xl border bg-card p-5 shadow-xl transition-opacity data-ending-style:opacity-0 data-starting-style:opacity-0 sm:p-6">
          <div className="flex items-start justify-between gap-4">
            <Base.Title className="text-xl font-bold">{title}</Base.Title>
            <Base.Close
              aria-label="Close"
              className="-m-2 grid size-10 shrink-0 cursor-pointer place-items-center rounded-lg hover:bg-muted"
            >
              <X className="size-5" aria-hidden />
            </Base.Close>
          </div>
          {description && (
            <Base.Description
              render={<div />}
              className="mt-2 text-muted-foreground"
            >
              {description}
            </Base.Description>
          )}
          <div className="mt-5">{children}</div>
        </Base.Popup>
      </Base.Portal>
    </Base.Root>
  );
}
