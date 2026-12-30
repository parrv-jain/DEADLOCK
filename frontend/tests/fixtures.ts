/** Real API replies, checked against the backend by its own tests. */
import { readFileSync } from "node:fs";

import type {
  BlockReason,
  ExtractResponse,
  PlanResponse,
  ReplanResponse,
} from "@/lib/api/schema";

const examples = JSON.parse(
  readFileSync(
    new URL("../../backend/app/api/response_examples.json", import.meta.url),
    "utf8",
  ),
);

export const planReply = (): PlanResponse => structuredClone(examples.plan);
export const replanReply = (): ReplanResponse =>
  structuredClone(examples.replan);

/** After the first application of that plan was handed in. Nobody knows how long it takes. */
export const startedReply = (): ReplanResponse =>
  structuredClone(examples.started);

/** The same, but the person was told that it takes five more days. */
export function toldReply(): ReplanResponse {
  const reply = startedReply();
  const told = { time_left: "reported", days_left: 5 } as const;
  Object.assign(reply.progress[0], told, { expected_on: "2026-02-05" });
  Object.assign(reply.case.in_progress[0], told);
  const plan = reply.result.plan!;
  plan.open_ended = [];
  plan.steps.forEach((step) => (step.dates_open = false));
  Object.assign(plan.steps[0], { finish_day: 5, duration_days: 5 });
  plan.steps[0].progress!.days_left = 5;
  return reply;
}

/** The same case with its last goal on hold for the given reason. */
export function onHold(reason: BlockReason): PlanResponse {
  const reply = planReply();
  const goal = reply.result.goals.at(-1)!;
  reply.result.outcome = "partial";
  reply.result.goals_blocked = [goal];
  reply.board.on_hold = [
    {
      item: goal,
      name: "The blocked document",
      reason,
      explanation: "Explanation from the backend.",
      deadlocks: [],
      unverified_leads: [],
      unlock_options: { sets: [["EX_SOMETHING"]], complete: false },
    },
  ];
  return reply;
}

export const extractReply = (): ExtractResponse =>
  structuredClone(examples.extract);
