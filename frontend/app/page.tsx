import {
  EyeOff,
  FileSearch,
  GitFork,
  RefreshCw,
  Route,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";

import { LoopExample } from "@/components/loop-example";
import { buttonVariants } from "@/components/ui/button";

const STEPS = [
  {
    title: "Tell us what happened",
    text: "Tick what you still have and what you need back. No ID numbers, no uploads.",
  },
  {
    title: "Find your recovery path",
    text: "See which document to apply for first, what to bring, and what each step costs.",
  },
  {
    title: "Recover step by step",
    text: "Mark what you get back. If an office refuses, get a new plan for what is left.",
  },
];

const ABILITIES: { icon: LucideIcon; title: string; text: string }[] = [
  {
    icon: GitFork,
    title: "Finds what depends on what",
    text: "Every requirement and every accepted alternative goes into one graph. If documents really are stuck in a loop, you see which ones, and what would open it.",
  },
  {
    icon: Route,
    title: "Works out the best order",
    text: "A solver compares the valid routes for the fastest, cheapest or least tiring plan. It says whether the result is proven to be the best.",
  },
  {
    icon: RefreshCw,
    title: "Plans again when things change",
    text: "A refusal, a recovered document or a new piece of evidence leads to an updated plan, with a clear list of what changed.",
  },
];

export default function Home() {
  return (
    <div className="mx-auto max-w-7xl px-4 sm:px-6">
      <section className="grid items-center gap-10 py-10 lg:grid-cols-[1.15fr_1fr] lg:gap-16 lg:py-16">
        <div>
          <h1 className="max-w-xl text-4xl font-extrabold tracking-tight sm:text-5xl">
            When everything is lost, find your way back.
          </h1>
          <p className="mt-5 max-w-xl text-lg text-muted-foreground">
            After a flood, fire or theft, replacing one document often requires
            another one you also lost. DEADLOCK works out what you can recover
            first, and what to do when offices send you in circles.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/start" className={buttonVariants({ size: "lg" })}>
              Start My Recovery
            </Link>
            <Link
              href="/demo"
              className={buttonVariants({ size: "lg", variant: "outline" })}
            >
              Try Interactive Demo
            </Link>
          </div>
          <p className="mt-4">
            Been here before?{" "}
            <Link
              href="/cases"
              className="font-semibold text-teal underline underline-offset-4"
            >
              Open my saved cases
            </Link>
          </p>
          <p className="mt-4 max-w-xl text-sm text-muted-foreground">
            No real rule has been verified yet, so complete plans are only
            available in the demo, which uses fictional rules. For your own case
            you get unverified leads to check with the office.
          </p>
        </div>
        <LoopExample />
      </section>

      <section className="border-t py-12" aria-labelledby="loops">
        <h2 id="loops" className="text-3xl font-bold tracking-tight">
          Why people get stuck
        </h2>
        <div className="mt-4 grid gap-6 text-lg text-muted-foreground md:grid-cols-2 md:gap-12">
          <p>
            Each office asks for proof from another office. Lose one document and
            the others replace it. Lose them all, and the requirements can form a
            closed loop: every application waits for the result of another.
          </p>
          <p>
            Most loops have a way out: an alternative document, a photocopy, a
            witness, a different procedure. DEADLOCK checks every recorded
            alternative before it calls something a deadlock.
          </p>
        </div>
      </section>

      <section className="border-t py-12" aria-labelledby="steps">
        <h2 id="steps" className="text-3xl font-bold tracking-tight">
          How it works
        </h2>
        <ol className="mt-6 grid gap-4 md:grid-cols-3">
          {STEPS.map((step, index) => (
            <li
              key={step.title}
              className="flex rounded-xl border bg-card shadow-card"
            >
              <span className="token-stub grid w-16 shrink-0 place-items-center font-mono text-3xl font-bold text-teal">
                {index + 1}
              </span>
              <div className="p-5">
                <h3 className="text-lg font-bold">{step.title}</h3>
                <p className="mt-1 text-muted-foreground">{step.text}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="border-t py-12" aria-labelledby="abilities">
        <h2 id="abilities" className="text-3xl font-bold tracking-tight">
          What DEADLOCK does for you
        </h2>
        <ul className="mt-6 divide-y">
          {ABILITIES.map(({ icon: Icon, title, text }) => (
            <li
              key={title}
              className="grid gap-2 py-5 md:grid-cols-[2rem_18rem_1fr] md:gap-6"
            >
              <Icon className="size-7 text-teal" aria-hidden />
              <h3 className="text-xl font-bold">{title}</h3>
              <p className="max-w-2xl text-lg text-muted-foreground">{text}</p>
            </li>
          ))}
        </ul>
      </section>

      <section className="grid gap-4 border-t py-12 md:grid-cols-2">
        <div className="rounded-xl border bg-card p-6 shadow-card">
          <EyeOff className="size-7 text-teal" aria-hidden />
          <h2 className="mt-3 text-2xl font-bold">Your details stay yours</h2>
          <p className="mt-2 text-muted-foreground">
            There is no account. The planning service receives your ticked
            answers to work out a plan. It stores them only if you choose to save
            your case, and you can delete it at any time. Otherwise the only copy
            is in this browser tab, until you close it or start over. Entering
            your details manually sends nothing to an AI service. Descriptions
            in your own words do go to an external one, so they are only open
            for the demonstration, with invented stories.
          </p>
        </div>
        <div className="rounded-xl border bg-card p-6 shadow-card">
          <FileSearch className="size-7 text-teal" aria-hidden />
          <h2 className="mt-3 text-2xl font-bold">You can check every rule</h2>
          <p className="mt-2 text-muted-foreground">
            Each real rule shows the official page it came from and whether a
            person has verified it. Unverified rules never enter a plan.
          </p>
          <Link
            href="/rules"
            className={buttonVariants({ variant: "outline", className: "mt-4" })}
          >
            See all rules
          </Link>
        </div>
      </section>
    </div>
  );
}
