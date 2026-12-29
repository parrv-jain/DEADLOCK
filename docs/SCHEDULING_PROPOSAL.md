# Proposal: immediate steps without a false day

**Status: a proposal. Nothing here is implemented.** It needs the project owner's approval. Date: 29 December 2026.

## The problem

Every step in a plan takes at least one day. A download that UIDAI calls instant is labelled "immediate", but the plan still counts a day for it. Three immediate steps in a row look like three days.

The day is there for a reason. The optimiser has only one notion of order, time: an item is ready before it is used. If two steps took zero days, each could rest on the other's result on the same day, and the plan would contain a circle that nobody can start. One day per step makes that impossible, at the price of dates that are too long.

So one number does two jobs: how long a step takes, and what comes first. The proposal is to separate them.

## Options compared

| Option | Stops circular plans | Honest dates | Drawback |
|---|---|---|---|
| 1. Keep one day | Yes | No, too long | Already known |
| 2. Count in hours or minutes | Yes | No | Needs an invented length for every immediate step, which no source states. Office days and minutes do not mix |
| 3. Zero days and nothing else | **No** | Yes | In a test with random cases, it accepted 90 circular plans out of 1,193 |
| 4. Fix the order beforehand, from the reachability steps | Yes | Yes | The first way to reach an item need not be the best. It can cut off the optimal plan |
| 5. Find circles afterwards, forbid them and solve again | Yes | Yes | Number of rounds unknown, harder to explain and to keep within the time limit |
| 6. **Zero days, plus an order number for each item** | Yes | Yes | More variables |

## Recommendation: option 6

Each item gets a whole number, its place in the order. If a step uses an item, the result must have a higher number than the item. Numbers cannot rise all the way round a circle, so no circle fits, whatever the durations are. Time then only measures time.

In terms of the current model in [optimizer.py](../backend/app/engine/optimizer.py):

```
rank[i]                         1 .. number of items
pick[r, g, i]  =>  rank[i] + 1 <= rank[item of r]      new
pick[r, g, i]  =>  finish[i] <= start[r]               as today
duration[r] >= 0                                       today: >= 1
```

**Only where it is needed.** A circle can only be false if every step in it takes zero days. The new rule is therefore added only inside loops made of immediate steps. All other cases produce exactly the model of today. The demonstrations have no immediate steps, so their plans cannot change.

The order number is a tool for the solver. It is not shown to users and says nothing about time.

## Evidence so far

A throwaway prototype outside the repository, run on 29 December 2026:

- 1,193 random small cases with many immediate steps, compared with trying every combination of routes: **no wrong plan, no missed plan**. 510 of the cases were impossible, and it recognised all of them.
- Every tenth case was solved twice, with the same result.
- The current planner, scenario and real-rule tests passed with the prototype in place of the optimiser. In them, every step still takes at least a day.
- Artificial stress case, entirely immediate and full of loops: 40 routes took 0.4 s instead of 0.1 s. With 120 routes, the solver found a valid plan but did not prove it optimal within 5 s. Today there are 35 real routes, with one official immediate step among those proposed for approval. If time runs out, the app already says that a better plan may exist.

This tests the optimiser only. The other parts below have not been changed or tried.

## What would change

| Part | Change |
|---|---|
| `rules/models.py` | An immediate result is `days: 0`. Zero without `immediate: true` stays an error, so it is never written by accident |
| `optimizer.py` | The order numbers, as above. The comment that explains why one day is needed goes |
| `schedule.py` | Within one day, repeat until nothing more can start. Today it gives up if no later day follows. Each step also gets a sequence number |
| `plan_check.py` | Replays the steps one by one in their stated sequence. An item counts only after the step that produced it. It keeps its own logic and shares none with the optimiser |
| `reachability.py`, `deadlock.py`, `graph.py` | None. They do not use time, so AND/OR handling and deadlock detection stay as they are |
| Balanced objective | A plan may now take 0 days in total. Division by a range of zero has to be checked |
| Replanning | Finished steps stay fixed. Steps of the same day are compared by sequence |
| API and types | A new `sequence` field, and `duration_days` may be 0. `openapi.json` and `schema.ts` are generated again |
| Plan page | "Same day" instead of "1 day", and steps of one day shown in order. The timeline needs a visible mark for a step of zero length |

**Rules without an official time are not affected.** "Immediate" stays reserved for results that a source calls immediate. The 1-day estimates, for example for the 1947 helpline, stay estimates until a person decides otherwise. A step that is immediate only while an office is open also stays at one day.

## Regression tests to write first

1. Two immediate steps that need each other are impossible. So is a longer circle, and a route that needs its own result.
2. A circle with one step of a day or more is still impossible.
3. A circle with a way out uses the way out, in the right order.
4. A chain of immediate steps finishes on day 0, in the right sequence. Followed by a 3-day step, it finishes on day 3.
5. Parallel immediate steps, "2 of 3" requirements, and one item for each group.
6. Random small cases against every combination of routes, for all four objectives.
7. The checker rejects a hand-made circular plan, a wrong sequence and an item used before it exists.
8. The scheduler returns nothing for a set of routes that cannot start.
9. The same input gives the same plan and sequence, whatever the order of the rules.
10. All demonstrations give the same plans, totals and deadlocks as today, compared with stored results.
11. A balanced plan works when the fastest plan takes 0 days.
12. Recovered, refused and new-evidence events with immediate steps.
13. A rule with `days: 0` but without `immediate: true` is refused.
14. The time limit is respected, and a plan that is not proven optimal says so.

## Decision needed

- Approve option 6 with the restriction to loops of immediate steps, or keep one day for now.
- If approved: whether it should come before or after the rules are verified. It does not depend on them.

Until then, plans stay correct about order and too long in days, never too short.
