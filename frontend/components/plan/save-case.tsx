"use client";

import { CloudOff, Save } from "lucide-react";
import Link from "next/link";

import { Loading, Notice, Problem, Status } from "@/components/ui/basics";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { paths, type ApiProblem } from "@/lib/api/client";
import type { SavedPlanCheck } from "@/lib/api/schema";
import { count, list } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { day, moment, outdatedReasons } from "@/lib/saved";
import type { SavedRef } from "@/lib/session";
import type { NameOf } from "@/lib/view";

/** Offers to save. Nothing is stored before the user has read what that means. */
export function SaveOffer({ busy, onOpen }: { busy: boolean; onOpen: () => void }) {
  return (
    <section
      aria-labelledby="save"
      className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border border-dashed border-input bg-card px-4 py-2"
    >
      <div className="flex min-w-0 flex-1 basis-72 flex-wrap items-baseline gap-x-2">
        <h2 id="save" className="font-bold">
          This plan is only in this browser tab
        </h2>
        <p className="text-sm text-muted-foreground">
          Save it to come back later. You do not need an account.
        </p>
      </div>
      <Button size="sm" variant="outline" disabled={busy} onClick={onOpen}>
        <Save aria-hidden />
        Save this case
      </Button>
    </section>
  );
}

export function SaveDialog({
  busy,
  problem,
  onSave,
  onClose,
}: {
  busy: boolean;
  problem: ApiProblem | null;
  onSave: () => void;
  onClose: () => void;
}) {
  // Says how long cases are kept, and whether they can be saved at all right now.
  const { data, problem: offline, retry } = useApi(paths.savedCases());
  return (
    <Dialog open onClose={onClose} title="Save this case?">
      {offline ? (
        <Problem
          problem={offline}
          onRetry={retry}
          note="Nothing was saved. Your plan stays in this tab."
        />
      ) : !data ? (
        <Loading>Checking whether cases can be saved…</Loading>
      ) : (
        <>
          <SaveTerms days={data.retention_days} />
          {problem && (
            <div className="mt-4">
              <Problem
                problem={problem}
                note="Nothing was saved. Your plan stays in this tab."
              />
            </div>
          )}
          <div className="mt-5 flex flex-wrap gap-3">
            <Button size="lg" disabled={busy} onClick={onSave}>
              {busy ? "Saving…" : "Save this case"}
            </Button>
            <Button size="lg" variant="outline" onClick={onClose}>
              Not now
            </Button>
          </div>
        </>
      )}
    </Dialog>
  );
}

export function SaveTerms({ days }: { days: number }) {
  return (
    <div className="space-y-4">
      <div>
        <h3 className="font-bold">What is stored on the server</h3>
        <ul className="list-disc pl-5">
          <li>What happened, as the choice you made, for example a flood</li>
          <li>Which documents you ticked, and which you need</li>
          <li>Your answers to the questions, and what matters most to you</li>
          <li>
            Your plans, and what you report later: which applications are in
            progress and since when, refusals, recovered documents, fees, visits
            and days
          </li>
          <li>When you saved the case and when you last used it</li>
        </ul>
        <p className="mt-1">
          No name, no contact details, no ID or application numbers, no scans, and nothing that
          you described in your own words.
        </p>
        <p className="mt-1">
          We keep this only so that you can come back to your plan. We do not
          use it for anything else.
        </p>
      </div>
      <div>
        <h3 className="font-bold">Who can open it</h3>
        <p>
          Only this browser, by means of a cookie. That includes everybody who
          uses it, so be careful on a shared computer. If you delete the cookies
          of this site, or change to another device,{" "}
          <strong>nobody can open the case again</strong>, and we cannot bring
          it back for you. Whoever runs the database can read what is stored.
        </p>
      </div>
      <div>
        <h3 className="font-bold">For how long</h3>
        <p>
          Until you delete it under “My cases”, or until {count(days, "day")}{" "}
          after you last used it. Backups of the database may keep a copy for longer.
        </p>
      </div>
    </div>
  );
}

/** Whether what is on the screen is really saved. */
export function SavedBar({
  saved,
  saving,
  unchecked,
  onRetry,
  onDelete,
  onKeep,
}: {
  saved: SavedRef;
  /** What is being worked on, if anything. */
  saving: string | null;
  unchecked: ApiProblem | null;
  onRetry: () => void;
  onDelete: () => void;
  onKeep: () => void;
}) {
  if (saved.gone) {
    return (
      <Notice
        tone="blocked"
        title="This saved case can no longer be opened"
        action={
          <Button variant="outline" size="sm" onClick={onKeep}>
            Go on without saving
          </Button>
        }
      >
        It was deleted, it has expired, or the cookie of this browser is gone.
        What you see is a copy in this tab. You can go on with it, and save it
        again as a new case.
      </Notice>
    );
  }
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border bg-card px-4 py-3 shadow-card">
      {saving ? (
        <Status tone="pending">{saving}…</Status>
      ) : unchecked ? (
        <Status tone="pending" icon={CloudOff}>
          Copy in this tab
        </Status>
      ) : (
        <Status tone="good">Saved</Status>
      )}
      <p className="min-w-0 flex-1 basis-64 text-sm text-muted-foreground">
        {unchecked ? (
          <>
            {unchecked.message} You see how the case was at{" "}
            {moment(saved.updatedAt)}.
          </>
        ) : (
          <>
            Last change {moment(saved.updatedAt)}. Kept until{" "}
            {day(saved.expiresAt)}, and longer if you open it.
          </>
        )}
        {saved.changedElsewhere && (
          <span className="block font-semibold text-ink">
            The case was changed in another tab. This is its newest state.
          </span>
        )}
      </p>
      <div className="flex flex-wrap gap-2">
        {unchecked && (
          <Button variant="outline" size="sm" disabled={!!saving} onClick={onRetry}>
            Try again
          </Button>
        )}
        <Link
          href="/cases"
          className={buttonVariants({ variant: "outline", size: "sm" })}
        >
          All my cases
        </Link>
        <Button variant="ghost" size="sm" disabled={!!saving} onClick={onDelete}>
          Delete this case
        </Button>
      </div>
    </div>
  );
}

/** A plan that may no longer be followed. Nothing can be reported until there is a new one. */
export function OutdatedPlan({
  check,
  titleOf,
  busy,
  onRemake,
}: {
  check: SavedPlanCheck;
  titleOf: NameOf;
  busy: boolean;
  onRemake: () => void;
}) {
  const steps = (routes: string[]) => list(routes.map(titleOf));
  const changed = check.changed_routes.filter(
    (route) => !check.unusable_routes.includes(route),
  );
  return (
    <Notice
      tone="pending"
      title="This plan is out of date. Do not follow it."
      action={
        <Button disabled={busy} onClick={onRemake}>
          Make a new plan
        </Button>
      }
    >
      {outdatedReasons(check).map((reason) => (
        <p key={reason}>{reason}</p>
      ))}
      {check.unusable_routes.length > 0 && (
        <p>May not be used any more: {steps(check.unusable_routes)}.</p>
      )}
      {changed.length > 0 && <p>The rule has changed for: {steps(changed)}.</p>}
      <p className="mt-1">
        Your answers and progress stay as they are. This plan stays in the
        history.
      </p>
    </Notice>
  );
}
