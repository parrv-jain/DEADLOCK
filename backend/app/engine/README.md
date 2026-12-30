# Planning engine

Pure Python: typed inputs in, typed results out. No database, HTTP, LLM, files or clock; a test enforces this. Later phases build on `analyse`, `make_plan` and `graph_view`.

```python
analysis = analyse(rule_set, case, mode=Mode.VERIFIED, today=today, max_age_days=90)
view = graph_view(rule_set, analysis)
result = make_plan(
    rule_set, case, Objective.FASTEST, mode=Mode.VERIFIED, today=today, max_age_days=90
)
to_json_dict(analysis)  # plain JSON; FastAPI can also return the dataclasses directly
```

A `Case` holds the confirmed facts: items held, goals, answers, jurisdiction, routes that were refused, and applications in progress. Invalid input raises `CaseError` with every problem.

## How it decides

1. **Choose routes.** Leave out routes for another jurisdiction, for other people, refused, unverified, or with an unanswered question. Unanswered never counts as yes.
2. **Reach.** Start with what is held, use every route whose groups are all satisfied, and repeat until nothing changes. The round number says how many steps deep an item is.
3. **Explain what is blocked.** Pretend every *dead end* (a blocked item with no usable route) were supplied. Whatever is still blocked is blocked by loops alone: `circular`.
4. **Find deadlocks.** Among those, a deadlock is a loop that stays shut even if everything outside it were available.

A loop in the graph is therefore never enough to call something a deadlock:

| Cycle status | Meaning |
|---|---|
| `escaped` | Something held, or a route from outside, opens it |
| `blocked` | There is a way in, but it is blocked for another reason |
| `deadlock` | It contains a genuine deadlock |

| Blocked reason | What it tells the user |
|---|---|
| `circular` | In a deadlock, or waiting for one |
| `missing_prerequisite` | Needs something they do not have. `root_causes` says what |
| `eligibility_unknown` | A question must be answered |
| `no_verified_route` | Only unverified routes exist: a gap in our data |
| `no_known_route` | No rule at all: a gap in our data |
| `route_refused` | Every route that applies was refused |
| `not_eligible` | No route applies to this person |

An item can be blocked in several ways. `reason` is the main one; `root_causes`, `deadlocks` and `unverified_leads` carry the rest.

## Graph

Requirements are never flattened. Each kind of logic is its own node:

```
item --option--> group --requires--> route --obtains--> item --goal--> goal
                 condition --eligibility--> route
```

`logic` says how many incoming edges a node needs: `any` for items (OR), `all` for routes (AND), `at_least` with a number for groups.

If `one_item_per_group` is set on a route, all its groups can be `met` while the route is still blocked, because one item may not fill two of them. Use the route's `status`, not its groups, to decide.

## Plans

`make_plan` runs five steps:

1. **Analyse** the case as above. Only routes that are usable and reachable go on.
2. **Optimise** (`optimizer.py`): CP-SAT chooses the routes.
3. **Schedule** (`schedule.py`): every chosen action starts at the earliest possible place, a day and an order within that day.
4. **Check** (`plan_check.py`): do the steps one by one as listed and compare each with the rules, without trusting steps 2 and 3. A plan with any problem is never returned; the result is `failed` with the reasons in `problems`.
5. **Compare** up to three plans with different totals.

| Outcome | Meaning |
|---|---|
| `complete` | The plan reaches every goal |
| `partial` | It reaches some goals. `goals_blocked` lists the others, and `analysis` explains them |
| `blocked` | No goal can be reached |
| `nothing_to_do` | Every goal is already held |
| `time_limit` | The goals can be reached, but no plan was found in time |
| `failed` | An internal check failed |

### CP-SAT model

Variables: whether a route is used, which item fills which place in a requirement group, when each action starts, and when each item is ready. Constraints:

- Every goal is delivered, and each item by at most one route.
- A used route has exactly `at_least` picks in **every** group (AND). Each pick may be **any** item of the group (OR).
- A picked item is held, or delivered by a used route no later than the action starts.
- With `one_item_per_group`, an item is picked once per route. Otherwise one item may fill several groups.

#### Order without time

A result that comes at once takes 0 days, so time alone no longer says what comes first: two such steps could each rest on the other. Items that could form a circle within one day therefore get a **rank**, and what an item is made from must have a lower rank than the item.

Ranks are needed only inside loops (strongly connected components) of routes that take 0 days. A circle with a real day in it already contradicts the dates. Why this rules out every circle and loses no valid plan is proven in [SCHEDULING_PROPOSAL.md](../../../docs/SCHEDULING_PROPOSAL.md#why-this-is-enough). Ranks belong to the solver and never appear in a plan.

In a plan, `start_day` and `order_in_day` give the place of a step. The order starts at 1 every day. Steps with the same place do not wait for each other, and form one entry in `stages`. A step is `do_now` if it waits for nothing, so an immediate step that needs another one of the same day is `do_next`.

### Objectives

| Objective | Minimised in this order |
|---|---|
| `fastest` | days, cost, visits |
| `cheapest` | cost, days, visits |
| `fewest_visits` | visits, days, cost |
| `balanced` | score, days, cost, visits |

Remaining ties go to the plan with fewer actions, then to the lowest sum of the routes' positions in alphabetical order. Each stage is a separate solve that may not worsen the earlier ones.

The balanced score never adds days to rupees. Each measure becomes its distance from the best possible value, relative to its spread over the three single-objective plans:

```
score = sum of  weight * (value - best) / spread
```

Weights are whole numbers from 0 to 100, 1 each by default (`Weights`). The score is multiplied out to whole numbers. Only fees too large for 64-bit arithmetic cause rounding.

### Time and cost

- `elapsed_days` runs from start to finish. `processing_days` adds up all durations, so it is larger when work overlaps.
- Independent applications run in parallel. Days are calendar days. 0 days is a known answer, "on the same day", and only for results that an official source calls immediate.
- A shared prerequisite is obtained, paid for and counted once. Visits to one office are not combined.
- A fee range counts with its highest value, and its total is marked as an estimate. `fee_lowest_paise` keeps the lowest.
- Costs are official fees only. `estimated` names the totals that include estimates.
- A route with an unknown fee, duration or number of visits raises an error. It never counts as zero. A verified rule cannot have a time that leaves out the post.

### Applications in progress

An application that was handed in has a route, the days left (or unknown), whether the fee is paid, and the visits made. [progress.py](progress.py) turns what is left of it into a route of its own: it requires nothing, and costs only the remaining days, fee and visits. The planner uses it in place of the original. So nothing is counted twice, and an application in progress is never part of a loop, because nothing leads into it.

| Situation | What happens |
|---|---|
| Its document | Never available before the person reports it, whatever the dates say |
| Another route to the same document | Left out (`other_in_progress`) until the application is stopped, refused or finished |
| Days left unknown, or the expected day has passed | Counts 0 days, the least it can be. The route is in `Plan.open_ended`, and every step behind it has `dates_open` |
| Several plans, some with unknown times | Where days count, the solver first uses as few unknown times as possible. An unknown time never wins as "0 days" |
| Something it required is not held any more | `UNSUPPORTED_APPLICATION`: it stays on record, but no plan relies on it |
| Its rule is not usable any more | The same, with that reason |
| The plan does not need it | Allowed. It is not withdrawn, and the result says so |

A plan's totals count what is left. What was already paid is reported beside the plan, never inside it. If an actual fee is given, it is what was spent. It does not change the rule.

Handing in an application checks the rule as well: everything required must be held (`why_not_startable`).

`plan_check.py` works out the remaining days, fee and visits by itself, from the case and the original rule.

The engine has no clock. [services/progress.py](../services/progress.py) turns dates into days left, with the date in India.

### Solver status

`status` is about the chosen objective; `tie_breaks_proven` covers the later stages. Only `optimal` is proven to be the best. `feasible` is a valid plan that may not be the best, and `unknown` means time ran out, not that no plan exists. The solver uses one worker and a fixed seed, so equal input gives an equal result unless the time limit is reached. The limit (`SOLVER_TIME_LIMIT_SECONDS`, default 10) is shared by all runs for one result.

## Modules

| File | Purpose |
|---|---|
| `case.py` | Input, input checks, verified and demo modes |
| `eligibility.py` | Which routes apply |
| `progress.py` | What is left of applications in progress |
| `reachability.py` | The fixpoint |
| `graph.py` | The AND/OR graph |
| `deadlock.py` | Loops, deadlocks, smallest sets that unlock a goal |
| `analysis.py` | Runs the steps above |
| `objectives.py` | What fastest, cheapest, fewest visits and balanced mean |
| `optimizer.py` | The CP-SAT model |
| `schedule.py` | Earliest days and order within a day, totals, removal of unneeded actions |
| `plan_check.py` | Independent check of a finished plan |
| `planner.py` | Runs the planning steps |
| `compare.py` | What changed between two plans |
| `results.py`, `plan_results.py`, `view.py` | Output models |
| `explain.py` | Sentences built from results |

## Tests

From `backend`:

```bash
.venv/Scripts/python.exe -m pytest tests/test_same_day_plans.py tests/test_in_progress.py tests/test_random_plans.py
RANDOM_PLANS=20000 .venv/Scripts/python.exe -m pytest tests/test_random_plans.py   # more random cases
.venv/Scripts/python.exe -m tests.mutations        # does any test notice a broken line?
.venv/Scripts/python.exe -m benchmarks.scheduling  # speed, compared with an earlier commit
```

## Limits

- **The unblocking search looks for at most three items.** `unlock_options` tries every single item, then every pair, then every set of three, and stops at the first size that works. It also stops after 2,000 combinations (`MAX_UNLOCK_SIZE` and `MAX_UNLOCK_CHECKS` in `deadlock.py`).
  - `complete: true` with sets: these are all of the smallest sets.
  - `complete: false` with sets: these are of the smallest size, but there may be others.
  - `complete: false` without sets: nothing was found within the limits. A goal that needs four or more missing items ends here. It does **not** mean the goal cannot be unblocked.
  - `complete: true` without sets: no other item would help, for example because the goal has no usable route.
  - This affects suggestions only. Reachability, deadlocks and blocked reasons are always exact.
- The order within a day is a sequence, not a clock. Nobody checks whether all of it fits into office hours.
- Rounds count steps, not days. Dates are in the plan.
- **Alternatives are the best plans for the other objectives**, not every possible plan. At most three plans are returned, so next to a balanced plan the fewest-visits plan can be missing. Plans with equal totals count as the same plan.
- **Large inputs can hit the time limit.** On a development laptop, 60 heavily linked synthetic routes took 2 to 8 seconds for all four objectives, and with 120 most objectives ended without proof after 10 ([measurements](../../../docs/SCHEDULING_PROPOSAL.md#speed)). The result is then a valid `feasible` plan or `time_limit`.
- Plans start from day 0 and ignore holidays, office hours and appointments.
- One application per document can be in progress, although a person may hand in two.
- An unknown remaining time makes the plan's length a minimum. Nothing estimates how likely a delay is.
- An application whose requirements changed is not relied on, even if the office would still finish it.
