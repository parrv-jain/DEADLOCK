"use client";

import { FolderOpen } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useLayoutEffect, useState } from "react";

import { CaseCards } from "@/components/cases/case-cards";
import { DeleteDialog } from "@/components/cases/delete-dialog";
import {
  IconTile,
  Loading,
  Notice,
  Panel,
  Problem,
} from "@/components/ui/basics";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { paths } from "@/lib/api/client";
import type { SavedCaseSummary } from "@/lib/api/schema";
import { useApi, useSession } from "@/lib/hooks";
import { caseTitle } from "@/lib/saved";
import { sessionStore } from "@/lib/session";

/** `null` stands for a new case. */
type Next = SavedCaseSummary | null;

export function MyCases() {
  const router = useRouter();
  const { ready, session, pending, problem } = useSession();
  // Also asks again on every visit, because React runs its effects again.
  const { data, problem: listProblem, retry } = useApi(paths.savedCases());
  const [deleting, setDeleting] = useState<SavedCaseSummary | null>(null);
  /** What to open once the user agrees to lose the plan that is not saved. */
  const [replacing, setReplacing] = useState<{ next: Next } | null>(null);
  const busy = pending !== null;
  const unsaved = session !== null && !session.saved;

  // The page stays mounted, but hidden, after leaving it. No dialog may outlive the visit.
  useLayoutEffect(
    () => () => {
      setDeleting(null);
      setReplacing(null);
      sessionStore.dismissProblem();
    },
    [],
  );

  async function go(next: Next) {
    setReplacing(null);
    if (next === null) {
      if (session) sessionStore.reset(); // Otherwise keep answers that are not planned yet.
      router.push("/start");
    } else if (await sessionStore.openSaved(next.id)) {
      router.push("/plan");
    }
  }
  const ask = (next: Next) =>
    unsaved ? setReplacing({ next }) : void go(next);

  async function remove(entry: SavedCaseSummary) {
    if (await sessionStore.deleteSaved(entry.id)) {
      setDeleting(null);
      retry();
    }
  }

  return (
    <div className="mt-8 space-y-6">
      <p role="status" className={busy ? "font-semibold text-teal" : "sr-only"}>
        {busy ? `${pending}…` : ""}
      </p>
      {ready && unsaved && (
        <Notice
          tone="pending"
          title="The plan in this tab is not saved"
          action={
            <Link
              href="/plan"
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              Go to that plan
            </Link>
          }
        >
          It is gone when you close the tab. You can save it from the plan page.
        </Notice>
      )}
      {problem && !deleting && (
        <Problem problem={problem} onDismiss={sessionStore.dismissProblem} />
      )}
      {listProblem ? (
        <Problem problem={listProblem} onRetry={retry} />
      ) : !data ? (
        <Loading>Looking for your saved cases…</Loading>
      ) : (
        <>
          {data.cases.length ? (
            <CaseCards
              cases={data.cases}
              openId={session?.saved?.id ?? null}
              busy={busy}
              onOpen={(entry) =>
                session?.saved?.id === entry.id
                  ? router.push("/plan")
                  : ask(entry)
              }
              onDelete={(entry) => {
                sessionStore.dismissProblem();
                setDeleting(entry);
              }}
            />
          ) : (
            <Panel className="flex flex-col items-center py-12 text-center sm:py-14">
              <IconTile icon={FolderOpen} className="size-14" />
              <h2 className="mt-4 text-2xl font-bold">
                You have no saved cases in this browser
              </h2>
              <p className="mt-2 max-w-lg text-muted-foreground">
                Make a plan first. Then choose “Save this case” above it. You
                need no account. Cases are deleted {data.retention_days} days
                after you last used them, and cannot be opened once this
                site&apos;s cookies are deleted.
              </p>
            </Panel>
          )}
          <div className="flex flex-wrap items-center gap-3">
            <Button size="lg" disabled={busy} onClick={() => ask(null)}>
              Start a new case
            </Button>
            {data.cases.length >= data.most_cases && (
              <p>
                You have saved {data.cases.length} cases, which is the most.
                Delete one before you save another.
              </p>
            )}
          </div>
        </>
      )}

      {deleting && (
        <DeleteDialog
          title={caseTitle(deleting)}
          busy={busy}
          problem={problem}
          onDelete={() => void remove(deleting)}
          onClose={() => setDeleting(null)}
        />
      )}
      <Dialog
        open={replacing !== null}
        onClose={() => setReplacing(null)}
        title="Leave the plan that is not saved?"
        description="This tab has a plan that you have not saved. If you go on, it is deleted."
      >
        <div className="flex flex-wrap gap-3">
          <Button
            variant="destructive"
            onClick={() => replacing && void go(replacing.next)}
          >
            Go on without saving it
          </Button>
          <Link
            href="/plan"
            className={buttonVariants({ variant: "outline" })}
          >
            Go to that plan
          </Link>
        </div>
      </Dialog>
    </div>
  );
}
