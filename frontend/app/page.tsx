import {
  Database,
  EyeOff,
  FileSearch,
  FlaskConical,
  GitFork,
  History,
  KeyRound,
  LockKeyhole,
  MessageSquareQuote,
  Play,
  RefreshCw,
  Route,
  UserRoundX,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";

import { DescribeLink } from "@/components/describe-link";
import { LoopExample } from "@/components/loop-example";
import { IconTile, type TileTone } from "@/components/ui/basics";
import { buttonVariants } from "@/components/ui/button";

const STEPS = [
  {
    title: "Tell us what happened",
    text: "Tick what you still have and what you need back. No ID numbers, no uploads.",
  },
  {
    title: "See your way back",
    text: "Get the order of applications, what to bring to each, and what it costs in days, money and visits.",
  },
  {
    title: "Recover step by step",
    text: "Report what you applied for and what you received. If an office refuses, the plan is worked out again.",
  },
];

type Point = {
  icon: LucideIcon;
  tone?: TileTone;
  title: string;
  text: string;
};

const ABILITIES: Point[] = [
  {
    icon: GitFork,
    title: "“And” and “or” in one graph",
    text: "An office may want all of three papers, or any one of five. Every requirement and every accepted alternative is part of the same dependency graph.",
  },
  {
    icon: LockKeyhole,
    tone: "red",
    title: "Tells real deadlocks from loops",
    text: "Documents that need each other are only called a deadlock when no recorded way leads out. Everything else gets a route.",
  },
  {
    icon: KeyRound,
    title: "Smallest way to unlock",
    text: "If you are stuck, it searches for the fewest things that would open the loop, such as one statement or one old copy.",
  },
  {
    icon: Route,
    title: "Optimised, and honest about it",
    text: "A constraint solver looks for the fastest, cheapest or least tiring plan, and says whether the result is proven best.",
  },
  {
    icon: RefreshCw,
    tone: "amber",
    title: "Replans when things change",
    text: "A refusal, a found paper or a corrected answer gives a new plan, with time, cost and visits before and after.",
  },
  {
    icon: History,
    title: "Keeps track with you",
    text: "Applications in progress, money already spent and earlier plans stay on record, if you choose to save your case.",
  },
];

const TRUST: Point[] = [
  {
    icon: EyeOff,
    title: "No ID numbers",
    text: "Never enter Aadhaar, PAN or phone numbers. You only tick that you know a number. There is nothing to upload.",
  },
  {
    icon: UserRoundX,
    title: "No account",
    text: "Your answers go to the planning service to work out a plan, and stay in this browser tab until you close it.",
  },
  {
    icon: Database,
    title: "Saved only if you say so",
    text: "Saving stores your ticked answers and plans under a key that only this browser has. You can delete them at any time.",
  },
  {
    icon: MessageSquareQuote,
    title: "AI reads, it never decides",
    text: "AI can turn a description into suggested answers for you to check. It knows no rules and makes no plan. It is an external service, so it is only open for invented stories.",
  },
];

export default function Home() {
  return (
    <>
      <section className="on-navy bg-navy text-white">
        <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-12 sm:px-6 lg:grid-cols-[1.1fr_1fr] lg:gap-16 lg:py-20">
          <div>
            <h1 className="text-4xl leading-tight font-extrabold tracking-tight sm:text-5xl lg:text-6xl lg:leading-[1.08]">
              Lost your documents.{" "}
              <span className="block text-mint">Not your way forward.</span>
            </h1>
            <p className="mt-6 max-w-xl text-lg text-navy-muted sm:text-xl">
              After a flood, fire or theft, replacing one document often takes
              another one that is gone too. DEADLOCK works out what depends on
              what, finds a way through, and adapts when an office says no.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link
                href="/start"
                className={buttonVariants({ size: "lg", variant: "mint" })}
              >
                <Play aria-hidden />
                Start my recovery
              </Link>
              <DescribeLink />
              <Link
                href="/demo"
                className={buttonVariants({
                  size: "lg",
                  variant: "outline-navy",
                })}
              >
                <FlaskConical aria-hidden />
                Explore a demo
              </Link>
            </div>
            <p className="mt-4 max-w-xl text-sm text-navy-muted">
              “Describe my situation” uses an external AI service. For now it
              only takes invented stories, in a demonstration. Real cases are
              entered by hand, without AI.
            </p>
            <p className="mt-5">
              Been here before?{" "}
              <Link
                href="/cases"
                className="font-semibold text-mint underline underline-offset-4"
              >
                Open my saved cases
              </Link>
            </p>
          </div>
          <LoopExample />
        </div>
      </section>

      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <section className="py-14 lg:py-20" aria-labelledby="steps">
          <h2 id="steps" className="text-3xl font-bold tracking-tight">
            How it works
          </h2>
          <ol className="mt-8 grid gap-5 md:grid-cols-3">
            {STEPS.map((step, index) => (
              <li
                key={step.title}
                className="rounded-xl border bg-card p-6 shadow-card"
              >
                <span className="grid size-11 place-items-center rounded-full bg-navy font-mono text-xl font-bold text-mint">
                  {index + 1}
                </span>
                <h3 className="mt-4 text-xl font-bold">{step.title}</h3>
                <p className="mt-2 text-muted-foreground">{step.text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="border-t py-14 lg:py-20" aria-labelledby="abilities">
          <h2 id="abilities" className="text-3xl font-bold tracking-tight">
            Why it is more than a checklist
          </h2>
          <p className="mt-3 max-w-3xl text-lg text-muted-foreground">
            Lose one document and the others replace it. Lose them all, and the
            requirements can close into a loop, where every application waits
            for another. This is what DEADLOCK does about it.
          </p>
          <ul className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {ABILITIES.map(({ icon, tone, title, text }) => (
              <li
                key={title}
                className="rounded-xl border bg-card p-6 shadow-card"
              >
                <IconTile icon={icon} tone={tone} />
                <h3 className="mt-4 text-lg font-bold">{title}</h3>
                <p className="mt-1.5 text-muted-foreground">{text}</p>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="border-y bg-card" aria-labelledby="trust">
        <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:py-20">
          <h2 id="trust" className="text-3xl font-bold tracking-tight">
            Your details stay yours
          </h2>
          <ul className="mt-8 grid gap-x-8 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
            {TRUST.map(({ icon, title, text }) => (
              <li key={title}>
                <IconTile icon={icon} />
                <h3 className="mt-3 text-lg font-bold">{title}</h3>
                <p className="mt-1 text-muted-foreground">{text}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <section
          className="grid items-center gap-6 py-14 md:grid-cols-[auto_1fr_auto] lg:py-20"
          aria-labelledby="open-rules"
        >
          <IconTile icon={FileSearch} className="size-14" />
          <div>
            <h2 id="open-rules" className="text-2xl font-bold">
              You can check every rule
            </h2>
            <p className="mt-2 max-w-3xl text-lg text-muted-foreground">
              Each real rule names its official page and whether a person has
              confirmed it. Only confirmed rules enter a plan. So far these are
              few, so most real goals get labelled leads to check with the
              office. The demo shows every feature with fictional rules.
            </p>
          </div>
          <Link
            href="/rules"
            className={buttonVariants({ variant: "outline", size: "lg" })}
          >
            See all rules
          </Link>
        </section>
      </div>
    </>
  );
}
