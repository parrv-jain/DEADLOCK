# Immediate steps: how same-day results are planned

**Status: approved and implemented** on 29 December 2026. This page began as a proposal; the options and the reasons are kept below. How the parts work today: [engine README](../backend/app/engine/README.md#order-without-time).

## The problem

Every step in a plan used to take at least one day. A download that UIDAI calls instant was labelled "immediate", but the plan still counted a day for it. Three immediate steps in a row looked like three days.

The day was there for a reason. The optimiser had only one notion of order, time: an item is ready before it is used. If two steps took zero days, each could rest on the other's result on the same day, and the plan would contain a circle that nobody can start. One day per step made that impossible, at the price of dates that were too long.

So one number did two jobs: how long a step takes, and what comes first. They are now separate.

## Options compared

| Option | Stops circular plans | Honest dates | Drawback |
|---|---|---|---|
| 1. Keep one day | Yes | No, too long | Already known |
| 2. Count in hours or minutes | Yes | No | Needs an invented length for every immediate step, which no source states. Office days and minutes do not mix |
| 3. Zero days and nothing else | **No** | Yes | Accepts every circle of immediate steps. A test keeps showing this |
| 4. Fix the order beforehand, from the reachability steps | Yes | Yes | The first way to reach an item need not be the best. It can cut off the optimal plan |
| 5. Find circles afterwards, forbid them and solve again | Yes | Yes | Number of rounds unknown, harder to explain and to keep within the time limit |
| 6. **Zero days, plus an order number for each item** (chosen) | Yes | Yes | More variables |

## The design

Five things that were one before:

| Notion | Where | Meaning |
|---|---|---|
| Processing time | `duration_days` | Calendar days from application to result. 0 only if an official source says that it comes at once |
| Logical order | `rank` in the solver, `after` in a plan | What must exist before what. Never shown as time |
| Order of doing | `number`, and `order_in_day` within a day | The sequence for the person. Equal places do not wait for each other |
| Availability | `finish_day`, and the next place within that day | From when a result can be used |
| Completion | `elapsed_days` | When the last result is there. Can be 0 |

**0 days means "on the same calendar day".** It does not mean within minutes, and no page or message says so. An unknown time is `null`, keeps a rule a draft, and is never turned into 0.

In the optimiser, for a route `r` that delivers `j`, uses `i` for a requirement and takes `d` days:

```
pick[r, i]  =>  finish[i] <= start[r]        what is used is ready
use[r]      =>  finish[j]  = start[r] + d    d >= 0
pick[r, i]  =>  rank[i] + 1 <= rank[j]       only if d = 0 and i, j are in the same loop L
rank[i] in 1 .. |L|
```

The **loops** are the strongly connected components, with at least one edge, of the graph `i -> j` over all routes with `d = 0`. What the person already has is left out of it. Each constraint applies only if the solver really picks the item, so routes and options that are not chosen impose no order.

### Why this is enough

**No circle survives.** Suppose the chosen steps support each other in a circle: `i1` is used to get `i2`, and so on, until `ik` is used to get `i1`. Held items are not part of it, because nothing is needed to have them.

1. For each step, `finish[next] = start + d >= finish[this] + d`. Adding this up around the circle gives `0 >= d1 + ... + dk`. No duration is negative, so every one is 0. A circle with one real day in it is already impossible because of time.
2. So every edge of the circle belongs to a route with 0 days. Its items reach each other in the graph of those routes, so they lie in the same loop `L`.
3. The rank constraint therefore applies to every edge, and gives `rank[i1] < rank[i2] < ... < rank[ik] < rank[i1]`. That is impossible.

The argument uses only what is chosen: which item each pick stands for and which route delivers it. OR, "2 of 3" and nested groups only change *which* picks are possible, so they are covered. A route that needs its own result is a circle of length 1.

**No valid plan is lost.** Take any plan without a circle. Its used items have an order in which each comes after what it was made from. Within a loop `L`, number the delivered items 1, 2, 3 ... in that order. That is at most `|L|` numbers, every rank constraint holds, and items that are not delivered can take any number. So the optimum is the same as if circles had been forbidden directly.

Without immediate routes that form a loop there are no ranks, and the model is the one from before.

### The other parts

| Part | What it does |
|---|---|
| `schedule.py` | Places are pairs of day and order. A result with 0 days can be used at the next order of the same day. Returns nothing if a step could never start |
| `plan_check.py` | Does the steps one by one as listed. A result counts only after its step, at a later place. It works out the earliest places again by repeated improvement, not with the scheduler's rounds. It now also checks numbering, order, stages, what each step waits for, and "do now" |
| `reachability.py`, `deadlock.py`, `graph.py` | Unchanged. They never used time |
| Replanning | Unchanged in principle: finished steps are held items. A move within a day is reported too |

**Do now** still means that everything needed is there. An immediate step that waits for another one of the same day is **do next**.

## Evidence

A proof covers the model, not the code. These checks cover the code:

| Check | Result on 29 December 2026 |
|---|---|
| Hand-made cases, written first | 10 kinds of circle, chains, parallel steps, AND, OR, "2 of 3", wrong plans for the checker. With the durations changed and nothing else, all 8 circles without a real day were accepted |
| Random small cases against a separate definition of the best plan ([reference.py](../backend/tests/reference.py)), all four objectives | 19,476 cases (numbers 0 to 19,999, less those without a goal): no difference. In 5,933 every goal could be had, in 13,543 at least one could not. Every test run repeats the first 2,342 |
| Mistakes put into the code on purpose, one at a time ([mutations.py](../backend/tests/mutations.py)) | 33 of 33 noticed by a test. With applications in progress, which came later: 49 of 49 |
| The nine earlier demonstrations | The same plans, dates, totals and deadlocks as recorded before the change |

The reference tries every choice of routes and follows proofs ("this can be had without itself anywhere below"). It uses neither ranks nor rounds. Random cases have at most 6 items and 9 routes, so they say little about size; that is what the benchmark is for.

### Speed

`python -m benchmarks.scheduling` from `backend`. Same machine, 10 seconds for all four objectives together, one solver thread, median of 3 runs. "Before" is commit `5a377f2`, which counted one day for immediate steps.

| Problem | Before | Now | Proven best, before / now |
|---|---|---|---|
| Nine demonstrations | up to 0.10 s | up to 0.10 s | all / all |
| Real rules as if approved, one goal / three goals | 0.04 / 0.11 s | 0.05 / 0.21 s | all / all |
| 30 routes, no loops, half immediate | 0.65 s | 0.65 s | 4 / 4 |
| 30 routes, one big loop, all immediate | 0.70 s | 0.81 s | 4 / 4 |
| 60 routes, no loops, none / half / all immediate | 8.2 / 5.0 / 7.6 s | 7.9 / 4.4 / 1.9 s | 3, 3, 3 / 3, 3, 4 |
| 60 routes, one big loop, half / all immediate | 1.7 / 2.6 s | 1.9 / 2.5 s | 4, 4 / 4, 4 |
| 120 routes, no loops, none / half / all immediate | 11.0 / 10.8 / 10.8 s | 11.3 / 8.6 / 11.0 s | 1, 1, 0 / 1, 1, 1 |
| 120 routes, one big loop, all immediate | 5.6 s | 7.3 s | 3 / 3 |
| 10 items with 12 routes each, half immediate | 10.3 s | 10.3 s | 0 / 0 |

- Single timings vary by up to half between runs, so small differences mean nothing.
- Every case gave a valid plan for every objective. No run ended without one. On a computer that is busy with other work, 120 routes can end without a plan: that happened once, and not again when nothing else ran.
- **The ranks cost up to about a quarter more time** in big loops of immediate routes (120 routes: 7.3 s, against 5.8 s without them, where the answer is wrong). Elsewhere they cost nothing, because there are none.
- **Beyond about 60 heavily linked routes the search often ends without proof**, before and now. The plan is then valid and labelled as not proven best. How good it is then depends on luck: over 6 random graphs of 120 routes for each mix, the cheapest plan found was sometimes dearer and more often cheaper than before.
- These numbers are from before [applications in progress](../backend/app/engine/README.md#applications-in-progress). They only take requirements away, and add no variable or constraint for a case without any.
- Memory stayed the same, 103 to 138 MB for the whole process.
- The time limit was not changed. The 35 real routes are far below these sizes.

## Limits

- The order within a day is a sequence, not a clock. Whether four immediate steps fit into one evening is for the person to judge.
- Only results that a source calls immediate take 0 days. The 1-day estimates, for example for the 1947 helpline, stay estimates.
- Among the real rules, two say "immediate": the e-Aadhaar download (awaiting approval) and the Delhi Police Lost Report (a draft). Neither is verified, so no real plan uses them yet.
