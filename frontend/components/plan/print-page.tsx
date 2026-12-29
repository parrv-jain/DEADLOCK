"use client";

import { ArrowLeft, Printer } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { flushSync } from "react-dom";

import { NoPlan } from "@/components/plan/dashboard";
import { PrintablePlan } from "@/components/plan/printable-plan";
import { Loading } from "@/components/ui/basics";
import { Button, buttonVariants } from "@/components/ui/button";
import { useSession } from "@/lib/hooks";
import { sessionStore, type Session } from "@/lib/session";

/**
 * Prints what this tab shows. Nothing is sent anywhere to make the page, so there is no
 * address under which somebody else could open it.
 */
export function PrintPage() {
  const { ready, session } = useSession();
  useEffect(() => void sessionStore.refreshSaved(), []);
  if (!ready) return <Loading>Opening your plan…</Loading>;
  return session ? <Sheet session={session} /> : <NoPlan />;
}

function Sheet({ session }: { session: Session }) {
  const { unchecked } = useSession();
  const [now, setNow] = useState(() => new Date());
  // The page can stay open for days. The paper has to show when it was really printed.
  useEffect(() => {
    const refresh = () => flushSync(() => setNow(new Date()));
    window.addEventListener("beforeprint", refresh);
    return () => window.removeEventListener("beforeprint", refresh);
  }, []);
  return (
    <>
      <div className="mb-8 flex flex-wrap items-center gap-3 border-b pb-6 print:hidden">
        <Button onClick={() => window.print()}>
          <Printer aria-hidden />
          Print or save as PDF
        </Button>
        <Link href="/plan" className={buttonVariants({ variant: "outline" })}>
          <ArrowLeft aria-hidden />
          Back to my plan
        </Link>
        <p className="basis-full text-muted-foreground">
          To get a file, choose “Save as PDF” in the print window. The page shows
          which documents you lost, so keep it to yourself.
        </p>
      </div>
      <PrintablePlan session={session} printedAt={now} isCopy={unchecked !== null} />
    </>
  );
}
