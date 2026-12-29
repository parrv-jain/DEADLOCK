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
