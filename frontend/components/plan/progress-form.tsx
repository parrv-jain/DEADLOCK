"use client";

import { useId, useState } from "react";

import { Problem } from "@/components/ui/basics";
import { Button } from "@/components/ui/button";
import { Choice } from "@/components/ui/choice";
import { Field } from "@/components/ui/field";
import { Segmented } from "@/components/ui/segmented";
import type { ApiProblem } from "@/lib/api/client";
import type { ApplicationInProgress, TimeLeft } from "@/lib/api/schema";
import { count, date, parseCount, parseRupees } from "@/lib/format";

/** How an application stands. There is no field for a reference number or for notes. */
export type Report = Omit<ApplicationInProgress, "route" | "reported_on">;

/** What the rule says, to choose from and to compare with. */
export type Usual = {
  days: number | null;
  isEstimate: boolean;
  /** Null if no source states it. */
  fee: number | null;
};

const EARLIEST = "2000-01-01";

export function ProgressForm({
  before,
  daysLeft,
  usual,
  today,
  submit,
  pending,
  problem,
  onSubmit,
}: {
  /** The last report. Null when the application is new. */
  before: ApplicationInProgress | null;
  /** Days left as of today, by the last report. */
  daysLeft: number | null;
  usual: Usual;
  today: string;
  submit: string;
  pending: boolean;
  problem: ApiProblem | null;
  onSubmit: (report: Report) => void;
}) {
  const name = useId();
  const [started, setStarted] = useState(before?.started_on ?? today);
  const [feePaid, setFeePaid] = useState(before?.fee_paid ?? false);
  const [paid, setPaid] = useState(
    before?.paid_paise == null ? "" : String(before.paid_paise / 100),
  );
  const [visits, setVisits] = useState(String(before?.visits_done ?? 0));
  const [timeLeft, setTimeLeft] = useState<TimeLeft>(
    before?.time_left ?? (usual.days === null ? "unknown" : "from_rule"),
  );
  const [days, setDays] = useState(
    before?.time_left === "reported" && daysLeft !== null ? String(daysLeft) : "",
  );
  const asksForFee = usual.fee !== 0 || feePaid;
  const problems = [
    !(started >= EARLIEST && started <= today) &&
      "The day must be today or earlier.",
    feePaid &&
      paid.trim() !== "" &&
      parseRupees(paid) === null &&
      "Use a plain amount, for example 150 or 150.50.",
    parseCount(visits) === null && "Use a whole number for the visits.",
    timeLeft === "reported" &&
      parseCount(days) === null &&
      "Say how many days are left, or choose another answer.",
  ].filter((text) => text !== false);
  const usualText =
    usual.days === null
      ? null
      : usual.days === 0
        ? "Normally the result comes on the same day."
        : `Normally ${usual.isEstimate ? "about " : ""}${count(usual.days, "day")} from the day you applied${usual.isEstimate ? ". This is an estimate" : ""}.`;
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (problems.length || pending) return;
        onSubmit({
          started_on: started,
          fee_paid: feePaid,
          paid_paise: feePaid ? parseRupees(paid) : null,
          visits_done: parseCount(visits) ?? 0,
          time_left: timeLeft,
          days_left: timeLeft === "reported" ? parseCount(days) : null,
        });
      }}
      className="space-y-5"
    >
      <Field
        type="date"
        label="When did you apply?"
        min={EARLIEST}
        max={today}
        required
        value={started}
        onChange={setStarted}
      />
      {asksForFee && (
        <div className="space-y-3">
          <Segmented<boolean>
            legend={<span className="font-bold">Have you paid the fee?</span>}
            options={[
              { label: "Yes", value: true },
              { label: "Not yet", value: false },
            ]}
            value={feePaid}
            onChange={setFeePaid}
          />
          {feePaid && (
            <Field
              label="How much (₹)? Leave empty if you are not sure."
              value={paid}
              onChange={setPaid}
            />
          )}
        </div>
      )}
      <Field
        label="Office visits made for it so far"
        value={visits}
        onChange={setVisits}
      />
      <fieldset>
        <legend className="font-bold">How much longer will it take?</legend>
        <div className="mt-2 space-y-2">
          {usualText && (
            <Choice
              type="radio"
              name={name}
              checked={timeLeft === "from_rule"}
              onChange={() => setTimeLeft("from_rule")}
              title="Nobody told me"
              text={usualText}
            />
          )}
          <Choice
            type="radio"
            name={name}
            checked={timeLeft === "reported"}
            onChange={() => setTimeLeft("reported")}
            title="I was told"
            text="For example by the office, or on a receipt."
          />
          {timeLeft === "reported" && (
            <Field
              label={`Days left, counted from today, ${date(today)}`}
              value={days}
              onChange={setDays}
            />
          )}
          <Choice
            type="radio"
            name={name}
            checked={timeLeft === "unknown"}
            onChange={() => setTimeLeft("unknown")}
            title="Nobody can say"
            text="The plan then shows no end date for it."
          />
        </div>
      </fieldset>
      {problems.length > 0 && (
        <ul role="alert" className="font-semibold text-red">
          {problems.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      )}
      {problem && (
        <Problem problem={problem} note="Your current plan is unchanged." />
      )}
      <Button
        type="submit"
        size="lg"
        className="w-full"
        disabled={pending || problems.length > 0}
      >
        {pending ? "Updating your plan…" : submit}
      </Button>
    </form>
  );
}

/** Two different things that must not be mixed up: giving up, and a wrong click. */
export function StopForm({
  pending,
  problem,
  onSubmit,
}: {
  pending: boolean;
  problem: ApiProblem | null;
  onSubmit: (byMistake: boolean) => void;
}) {
  const name = useId();
  const [byMistake, setByMistake] = useState<boolean | null>(null);
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (byMistake !== null && !pending) onSubmit(byMistake);
      }}
    >
      <div className="space-y-2">
        <Choice
          type="radio"
          name={name}
          checked={byMistake === false}
          onChange={() => setByMistake(false)}
          title="I have given this application up"
          text="What it cost stays in your history. DEADLOCK cannot withdraw it at the office for you, and it does not count on a refund."
        />
        <Choice
          type="radio"
          name={name}
          checked={byMistake === true}
          onChange={() => setByMistake(true)}
          title="I never applied. This was a mistake"
          text="It is removed as if it had not been marked."
        />
      </div>
      {problem && (
        <div className="mt-4">
          <Problem problem={problem} note="Your current plan is unchanged." />
        </div>
      )}
      <Button
        type="submit"
        size="lg"
        className="mt-5 w-full"
        disabled={pending || byMistake === null}
      >
        {pending ? "Updating your plan…" : "Update my plan"}
      </Button>
    </form>
  );
}
