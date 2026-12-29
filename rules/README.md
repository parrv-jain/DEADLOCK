# Rule files

These YAML files are the source of truth for recovery procedures. Check them from the project root:

```powershell
cd backend; .venv\Scripts\python.exe -m app.rules
```

Pass a file or folder to check something else. The command lists every problem with its file and field, and exits with 1 if there are any. `scripts\check.ps1` runs it too.

**Current state: every rule is a `draft`.** The cited pages were read on 2026-12-29 and quoted, but no person has verified them yet, so none can enter a guaranteed plan.

## Format

```yaml
dataset: official            # or synthetic. Required in every file; the two never mix.

items:
  - id: DOC_A                # CAPITALS, digits, underscores
    name: Shown to the user
    description: One line of help
    kind: document           # document | evidence | fact | benefit
    form: original           # documents only: original | photocopy | digital_copy
  - id: AGE_YEARS
    name: Age in completed years
    kind: fact
    answer: number           # facts only: yes_no | number

rules:
  - id: doc_a_by_post        # lower case. One rule is one route.
    title: Shown to the user
    obtains: DOC_A
    jurisdiction: delhi      # national | delhi
    office: Office or authority responsible
    eligibility:             # who the route is for; all must hold
      - {fact: AGE_YEARS, minimum: 18}          # minimum and/or maximum, inclusive
      - {fact: HAD_DOC_A, equals: true}         # yes/no facts
    one_item_per_group: false                   # true if one item may not fill two groups
    requires:                # what to bring; [] means nothing
      - purpose: Proof of address
        items: [DOC_B, DOC_C]
        at_least: 1          # default 1
    sources:
      - url: https://...
        title: Page title
        wording: The passage relied on, copied exactly
        checked_on: 2026-12-29                  # when a person compared the rule with the page
    fee: {paise: 5000, basis: official}         # official | estimate. null = not known
    duration: {days: 7, basis: official}        # calendar days, at least 1
    visits: {count: 1, basis: estimate}
    instructions: [First step, Second step]
    limitations: [Exceptions the user should see]
    open_questions: [What the source leaves unclear]
    verified_by: Name of the person
    status: draft            # draft | verified
```

`fee`, `duration`, `visits` and `requires` must always be written, so a forgotten value is never mistaken for "free" or "nothing needed".

| To say | Write |
|---|---|
| Any of these routes works (OR) | Several rules with the same `obtains` |
| All of these are needed (AND) | Several groups under `requires` |
| Any one of these documents | One group with several `items` |
| Any two of these documents | One group with `at_least: 2` |
| One document proves two things | List it in both groups (allowed by default) |
| For adults who never enrolled | `eligibility` |
| Two different sets of people qualify | Two rules |

Put something under `eligibility` when it describes the person and cannot be fetched. Put it under `requires` when they must have it, so the planner can find a way to get it.

Working days are converted to calendar days and marked `estimate`, with the official wording under `limitations`.

## What is rejected

- Missing or unknown fields, wrong types, repeated YAML keys, invalid jurisdictions
- Duplicate item or rule IDs, across all files
- References to unknown items (with a suggestion for typing mistakes)
- Negative fees or visits, and durations under one day
- Groups that ask for more items than they list, or that cannot be filled with different items when `one_item_per_group` is true
- Eligibility that tests a non-fact, uses the wrong kind of test, or has a minimum above its maximum
- `official` values without a source, and dates in the future
- Mixing official and synthetic files, official rules with a `.invalid` address, synthetic rules with any other address

**Circular requirements are accepted.** Finding and breaking loops is what DEADLOCK does.

## Verifying a rule

| Status | Meaning | Used in a guaranteed plan |
|---|---|---|
| `draft` | Not checked by a person, or something is still unclear | No |
| `verified` | A person compared it with the official page | Yes |
| `stale` | Verified, but a source was checked more than `RULE_MAX_AGE_DAYS` ago (default 90). Worked out, never written | No |

1. Open every source and compare it with the rule, line by line.
2. Resolve each entry in `open_questions` (from an official source or by asking the office) and delete it.
3. Fill in any `null` value. Use `estimate` if the source does not state it.
4. Set `checked_on` on every source to the day you read it, and `verified_by` to your name.
5. Set `status: verified` and run the check. It refuses if any step was missed.

If the page has changed or you are unsure, leave the rule as `draft`.

## Using rules in code

```python
rule_set = load_rules(path, today)                       # validated and immutable, or RuleLoadError
usable = verified_rules(rule_set, today, max_age_days)   # the only rules a guaranteed plan may use
```

Each `Rule` has the parts the planner needs: `obtains` and `requires` (graph), `eligibility` and `jurisdiction` (which routes apply to a case), `fee`, `duration` and `visits` (optimiser; never `None` in a verified rule), and a stable `id` (to mark a route as refused).

Synthetic scenarios for tests are in [backend/tests/fixtures/rules](../backend/tests/fixtures/rules/README.md).
