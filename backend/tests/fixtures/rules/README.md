# Synthetic scenarios

Invented rules for testing the graph and solver. **None of them describes a real procedure.** Items are called `DOC_A`, `EVIDENCE_A` and so on, and every source uses the reserved `.invalid` domain.

Load one file at a time: they reuse the same IDs on purpose. All rules are `verified` with `checked_on: 2026-01-01`, so tests must pass a fixed `today` (for example 2026-01-31) or the rules become stale.

| Scenario | Shows | Expected result when starting with nothing, unless stated |
|---|---|---|
| `chain` | Straightforward recovery | A, then B, then C |
| `multiple_prerequisites` | AND: three things needed at once | Holding EVIDENCE_A: A and B in parallel, then C. Without it, C is blocked |
| `shared_prerequisite` | One document needed by several others | A, then B and C in parallel, then D |
| `alternative_routes` | OR: a fast route and a cheap one | Holding A and B: `c_fast` for time, `c_cheap` for cost |
| `plan_choices` | Four ways to get C, each best for a different preference; shared and parallel work | A and B in parallel, then C and D. `c_fast`, `c_cheap`, `c_no_visit` or `c_balanced`, depending on the objective |
| `k_of_n` | Any two of three | Holding two pieces of evidence is enough, one is not |
| `one_document_many_groups` | One document fills several groups | Holding A alone gives B |
| `one_item_per_group` | The office wants a different item for each group | EVIDENCE_A alone is not enough; both are needed |
| `eligibility` | Routes for different people | Nothing answered: `eligibility_unknown`. Age 17: `a_child`. Age 18 and never registered: `a_adult_first_time` |
| `deadlock` | Circular dependency | A and B are both blocked: `circular` |
| `cycle_with_exit` | A loop with a way out | Holding EVIDENCE_A: A, then B. Without it, both are blocked |
| `deadlock_with_unverified_exit` | A loop whose only way out is a draft | Both blocked: `circular`. The draft is shown as a possible escape, never used |
| `two_deadlocks` | Independent deadlocks | A-B and C-D are separate deadlocks. E waits for the first. F is recoverable |
| `nested_cycles` | Two loops that share B | All blocked. Holding B unlocks A, C and D |
| `missing_prerequisite` | Needs something nobody issues | A is blocked: `missing_prerequisite` |
| `several_minimum_sets` | Two equally small ways to unblock | Either EVIDENCE_A or EVIDENCE_B |
| `draft_only` | Unverified procedure | A is blocked: `no_verified_route` |
| `refusal_with_alternative` | Office refusal and replanning | C by `c_fast`. If refused, by `c_slow`. If both are refused, C is blocked |

`backend/tests/test_engine_scenarios.py` checks every feasibility result here, and `test_planner.py` the choices between routes.

To see a scenario: `python -m app.demo cycle_with_exit --have EVIDENCE_A` (from `backend`, with the virtual environment's Python).
