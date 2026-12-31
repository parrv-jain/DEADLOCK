# Rule files

These YAML files are the source of truth for recovery procedures. Check them from the project root:

```powershell
cd backend; .venv\Scripts\python.exe -m app.rules
```

Pass a file or folder to check something else. The command lists every problem with its file and field, and exits with 1 if there are any. `scripts\check.ps1` runs it too.

**Current state: 2 rules are verified,** `aadhaar_download` and `aadhaar_order_pvc_card`. 8 rules await review, 25 are drafts and 2 were ruled out. The cited pages were read on 2026-12-29 by an AI assistant. Until a person has compared a rule with them, it cannot enter a guaranteed plan.

- [Verification packet](../docs/VERIFICATION_PACKET.md): the rules that still await approval, graded A, B or C. [All other rules](../docs/OPEN_RULES.md) are in a second file. Both are generated: run `python -m app.rules.packet` after changing a rule. A test fails if they are out of date.
- [Research report](../docs/RULE_RESEARCH.md): method, contradictions, sources that could not be read, what is missing.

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
    apply_by: [online, in_person]               # online | phone | post | in_person; any of them works
    application_url: https://...                # where to apply, or where that is explained
    application_page: form   # form (the service itself) | portal (start page of the site) | information (explains only)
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
        authority: Who publishes it
        section: Question 12, or page 9
        wording: The passage relied on, copied exactly. [...] marks text left out
        supports: [result, requires, fee]       # also eligibility, duration, visits, procedure
        published_on: 2025-06-09                # only if the source states it
        accessed_on: 2026-12-29                 # when the research read it. Not a verification
        checked_on: 2026-12-30                  # when a person compared the rule with the page
    fee: {paise: 5000, basis: official}         # official | estimate. null = not known
    duration: {days: 7, basis: official}        # calendar days until the person has the result
    visits: {count: 1, basis: estimate, note: Why this estimate}
    instructions: [First step, Second step]
    limitations: [Exceptions the user should see]
    conflicts: [Where official sources disagree, and what the rule follows]
    review_notes: [Readings that the reviewer should confirm]
    open_questions: [What the source leaves unclear]
    recommendation: {grade: B, reason: Why}     # advice for the reviewer, never an approval
    verified_by: Name of the person
    status: draft            # draft | review_ready | verified | rejected
    status_reason: Why it is no route           # rejected rules only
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
| The fee varies | `fee: {paise: 4000, lowest_paise: 3000}`. A plan counts the highest |
| It is free | `paise: 0` with `basis: official`, only if a source says so |
| The source says that it comes at once | `duration: {days: 0, immediate: true, basis: official}`. A plan counts it as the same day |
| It is probably quick, but no source says so | An estimate of at least 1 day, with a note. Never 0 |
| The days include delivery by post | `post: included` |
| The days end when it is posted | `post: extra`. The time until it arrives is unknown, so the rule stays a draft |
| Nobody states a value | `null`. The rule then stays a draft. Never 0 |
| A paper shows a number | List the paper beside the number, as in `[PAN_NUMBER_KNOWN, PAN_CARD_COPY]` |

Put something under `eligibility` when it describes the person and cannot be fetched. Put it under `requires` when they must have it, so the planner can find a way to get it.

Working days are converted to calendar days and marked `estimate`, with the official wording under `limitations`.

## What is rejected

- Missing or unknown fields, wrong types, repeated YAML keys, invalid jurisdictions
- Duplicate item or rule IDs, across all files
- References to unknown items (with a suggestion for typing mistakes)
- Negative fees, visits or days
- `days: 0` without `immediate: true`, `immediate: true` with any other number of days, and an immediate result that is only an estimate or comes by post
- `review_ready` or `verified` rules whose time leaves out the post
- Groups that ask for more items than they list, or that cannot be filled with different items when `one_item_per_group` is true
- Eligibility that tests a non-fact, uses the wrong kind of test, or has a minimum above its maximum
- `official` values without a source, and dates in the future
- `review_ready` or `verified` rules with an open question, an unknown fee, time or visit, or a part that no source supports. For real rules, `verified` also needs `checked_on` and `verified_by`
- `review_ready` rules that carry a person's check, and `rejected` rules without a reason and a source
- Grade A for a rule with an estimated fee or time, or with `review_notes`. Grade C for anything but a draft or rejected rule
- Mixing official and synthetic files, official rules with a `.invalid` address, synthetic rules with any other address

**Circular requirements are accepted.** Finding and breaking loops is what DEADLOCK does.

## Verifying a rule

| Status | Meaning | Used in a guaranteed plan |
|---|---|---|
| `draft` | Something is unknown or unclear | No, shown as a lead |
| `review_ready` | Complete, but no person has compared it with its sources | No, shown as a lead |
| `verified` | A person compared it with the official page | Yes |
| `stale` | Verified, but a source was checked more than `RULE_MAX_AGE_DAYS` ago (default 90). Worked out, never written | No, shown as a lead |
| `rejected` | Looked into and found not to be a route. Kept so that nobody adds it again | Never, not even as a lead |

1. Open every source and compare it with the rule, line by line.
2. Resolve each entry in `open_questions` (from an official source or by asking the office) and delete it.
3. Fill in any `null` value. Use `estimate` if the source does not state it.
4. Set `checked_on` on every source to the day you read it, and `verified_by` to your name.
5. Set `status: verified` and run the check. It refuses if any step was missed.
6. Add the rule's ID to `APPROVED` in `backend/tests/test_real_rules.py`, and write the packet again.

Only a person may do this. An AI assistant may prepare a rule up to `review_ready`.

If the page has changed or you are unsure, leave the rule as `draft`.

## Using rules in code

```python
rule_set = load_rules(path, today)                       # validated and immutable, or RuleLoadError
usable = verified_rules(rule_set, today, max_age_days)   # the only rules a guaranteed plan may use
```

Each `Rule` has the parts the planner needs: `obtains` and `requires` (graph), `eligibility` and `jurisdiction` (which routes apply to a case), `fee`, `duration` and `visits` (optimiser; never `None` in a verified rule), and a stable `id` (to mark a route as refused).

Synthetic scenarios for tests are in [backend/tests/fixtures/rules](../backend/tests/fixtures/rules/README.md).
