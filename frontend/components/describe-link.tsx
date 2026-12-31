"use client";

import { MessageSquareText } from "lucide-react";
import { useRouter } from "next/navigation";

import { Problem } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { useSession } from "@/lib/hooks";
import { sessionStore } from "@/lib/session";

/** The demonstration that has a story to describe. */
const STORY = "flood";

/** Opens the description with an invented case, the only kind that may go to the AI service. */
export function DescribeLink() {
  const router = useRouter();
  const { pending, problem } = useSession();
  return (
    <>
      <Button
        size="lg"
        variant="outline-navy"
        disabled={pending !== null}
        onClick={async () => {
          if (await sessionStore.loadScenario(STORY, true)) router.push("/start");
        }}
      >
        <MessageSquareText aria-hidden />
        Describe my situation
      </Button>
      {problem && (
        <div className="w-full text-ink">
          <Problem problem={problem} onDismiss={sessionStore.dismissProblem} />
        </div>
      )}
    </>
  );
}
