# Privacy

What DEADLOCK knows about people, where it is, and for how long. The app tells people the same before they save or send anything. This is a description of the software, not legal advice. Whoever offers the app to real people needs a privacy notice with their own name and contact.

## In short

- Using the app needs no account, no name and no contact details.
- Nothing is stored on the server until a person chooses **Save this case**.
- No analytics, no tracking, no advertising, no files from other websites. Fonts are served by the app itself.

## Where data is

| Where | What | How long |
|---|---|---|
| Browser tab (`sessionStorage`) | Ticked answers, the plan, progress | Until the tab is closed or the person starts over |
| Memory of the server | The network address of a request, only to count requests. Never logged or stored | Until its limit has recovered, or a restart |
| Memory of the page | A description and its suggestions | Until the page is reloaded or left |
| Cookie `__Host-deadlock_key` | A random key. Only after choosing to save | 30 days after the last use, or until the last case is deleted |
| Server, while it answers | The case of the request | Until the answer is sent |
| Database | Saved cases, see below | Until deleted, or 30 days after the last use |
| Backups | A copy of the database | As long as the operator keeps them. At most 7 days is recommended |
| Server log | Time, route pattern, status, duration, a random ID | As the operator decides |
| Google (Gemini) | An invented story, after removal of what looks like a number | By Google's terms. Only for demonstrations |

## What a saved case contains

The kind of incident (flood, fire, theft, other), which documents are lost, held and needed, yes/no answers and numbers up to 999 such as an age, preferences, plans, reported fees, visits and days, refusals, and when the case was saved and last used.

There is no field for a name, address, phone number, ID or application number, note or file. Codes are checked against the list of known documents, so an ID number cannot be stored in their place. A test lists every text column of the database.

It is still personal data: it describes one person's situation, and an age with rare answers can point to somebody.

## What people are told

| When | What |
|---|---|
| Before saving | What is stored and why, who can open it, for how long, how to delete it, that backups may keep a copy longer, that a lost key cannot be replaced, that everybody at this browser can open the case, that the operator can read it |
| Before a description | Which service gets the text, that it may keep it, not to write numbers or names, that removal of numbers does not catch everything, that only invented stories are allowed |
| On the check page | That the answers go to the planning service, which does not store them |

## Deleting

- **Delete this case** removes the case with its history and plans at once. With the last case, the key goes too.
- Deleting the cookies does not delete the case. It can no longer be opened by anybody and disappears when it expires.
- A lost key cannot be replaced. The server knows only a hash, and there is nothing to prove who a person is.
- A deleted case stays in older backups until those are deleted. After restoring one, deleted cases of the days since are back. See [DEPLOYMENT.md](DEPLOYMENT.md#after-a-restore).

## Checked on 30 December 2026

Every column and JSON field of the database, log lines, error messages, browser storage, the cookie, answers of the API, the print view, temporary files of the tools, test data and screenshots. All people and cases in tests and examples are invented.

## Before real people use it

- Name the operator, the contact and the purpose in a privacy notice, and have the applicable law checked, for example India's Digital Personal Data Protection Act.
- Decide how long logs and backups are kept, and write it down.
- Keep `AI_REAL_CASES=false` until the terms of the AI service and its billing have been reviewed.
