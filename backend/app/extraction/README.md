# Reading a description with AI

Turns "the flood took my Aadhaar card, but I have a photocopy" into suggestions for the checklist. The user checks them, and only then do they become answers. Everything works without this package: the checklist, the demonstrations, plans and replanning.

```
text -> redact -> prompt -> Gemini -> schema -> our own checks -> compare with the case
                                                                          |
     plan <- "This is right" <- whole case <- "Use these details" <- suggestions
```

**AI never plans.** The reply has no field for a rule, fee, time, office or plan. This package does not import the planner, and `/extract` never calls it. Tests enforce both.

| File | Task |
|---|---|
| `redaction.py` | Removes what looks like an ID number, contact detail or password |
| `prompt.py` | Instructions plus the names from one dataset. The user's text travels separately, as data |
| `output.py` | The form the model fills in, as JSON Schema with only the IDs of that dataset |
| `provider.py` | What the app expects of any model, and the kinds of failure |
| `gemini.py` | The only file that knows Google |
| `validation.py` | Checks IDs, values and quotes |
| `suggestions.py` | Finds contradictions, sorts open questions, writes warnings |
| `wording.py` | Every sentence shown to the user, in English, Hindi and Hinglish |
| `limits.py` | Requests per minute and at once |
| `../services/extraction.py` | Runs the steps and turns failures into API errors |

## Only fictional demonstrations for now

Until Google's terms and the billing of the key have been reviewed, `AI_REAL_CASES` stays `false`. Then

- the server refuses a description of a real case with `ai_demonstration_only`, before anything is sent,
- the website offers the description only in a demonstration, and asks for an invented story,
- real cases are entered manually, exactly as before.

Nobody can check whether a text typed into the demonstration is really invented. The page can only ask for it. What to settle before changing the setting is listed under [Privacy](#privacy).

## How the answer is checked

The model's answer is untrusted. A suggestion gets through only if

- the whole answer fits the schema. Otherwise nothing is used,
- its ID exists in the selected dataset. Real and synthetic items are never in one request,
- its value is allowed: yes or no, or a whole number from 0 to 999,
- **its quote really occurs in the text.** This stops invented findings. A number must also match the digits in its quote.

What fails is reported as unclear or left out. It is never repaired. There is no confidence score, because the model's own estimate would mean nothing. The user's words stand beside each suggestion instead.

A quote proves that the words are there, not that they were understood correctly. That is why the user confirms.

**No sentence from the model is ever shown.** The user sees catalogue names, their own words, and fixed sentences from `wording.py`. So a text that tricks the model can at most tick something wrong, visibly and next to its quote.

Contradictions are found by plain comparisons, never by the model: two statements about one document, a statement against an earlier answer, a goal that is still there, or an answer that a document disproves. None is settled automatically. Earlier answers stay until the user changes them.

## Provider

| | |
|---|---|
| SDK | [`google-genai`](https://pypi.org/project/google-genai/) 3.12.0, the official Google Gen AI SDK |
| API | Interactions API, which Google recommends for new code, with `store=False` |
| Model | `gemini-3.5-flash-lite`, set by `GEMINI_MODEL` |
| Output | JSON Schema through `response_format`, thinking level `low` |

Chosen on 29 December 2026 from the [models](https://aistudio.google.com/docs/models) and [deprecations](https://aistudio.google.com/docs/deprecations) pages, then tried with the key. It is stable, supports structured output and had no announced shutdown date. For the same short sentence, `gemini-3.8-flash` timed out after 30 s once and took 43 s once, while this model took 4 s. That is a small sample, so measure again before drawing conclusions. `gemini-2.5-flash`, `gemini-3.5-flash` and `gemini-3.7-flash` are still listed by the API but are routed to other models.

To change the model, set `GEMINI_MODEL`, restart, and run the live check below. It has to support structured output and the thinking level `low`.

The client is created in the background at startup, because importing the SDK takes seconds. Only passing failures (500, 502, 503, no connection) are repeated. All attempts share one time limit.

## Settings

In `backend/.env`. Only the key is needed, plus the model.

| Variable | Default | |
|---|---|---|
| `AI_ENABLED` | `true` | `false` switches AI help off, even with a key |
| `AI_REAL_CASES` | `false` | See [above](#only-fictional-demonstrations-for-now) |
| `GEMINI_API_KEY` | empty | Without it, AI help is off |
| `GEMINI_MODEL` | empty | `gemini-3.5-flash-lite` in `.env.example` |
| `AI_TIMEOUT_SECONDS` | 30 | For all attempts together. The website waits 45 s |
| `AI_MAX_ATTEMPTS` | 3 | |
| `AI_MAX_DESCRIPTION_CHARACTERS` | 2000 | |
| `AI_REQUESTS_PER_MINUTE` | 10 | For all users together |
| `AI_MAX_CONCURRENT` | 2 | |

The limits are counted in memory, per server process. Several instances each get their own. A public deployment also needs a limit per visitor, or one person can use up the quota.

## Privacy

- The text is redacted first. **This does not catch everything:** names, addresses and unusual formats stay in. The website warns before sending and while typing.
- The text and the model's answer are not stored, and not logged. A failure logs only its kind, for example `unavailable HTTP 503`.
- The browser keeps the text and the suggestions in memory, never in its storage. Reloading deletes them.
- Earlier answers stay on this server. They are not sent to Google.
- The key stays on the backend, in a `SecretStr`. `/ai/status` does not name the model or say what is wrong.

What Google does with the text depends on the account behind the key. From the [Additional Terms](https://aistudio.google.com/docs/terms), effective 23 March 2026, and the [abuse monitoring](https://aistudio.google.com/docs/usage-policies) page, read on 29 December 2026:

| | Without active billing ("Unpaid Services") | With active billing ("Paid Services") |
|---|---|---|
| Improving Google's products | Used for it | Not used for it |
| Human reviewers | May read it, separated from the account | Not described for product improvement |
| Abuse monitoring | Kept for 55 days | Logged for a limited time; the page says 55 days |

`store=False` switches off storage of the interaction. It does **not** switch off abuse monitoring.

**Before setting `AI_REAL_CASES=true`**, settle these points from the same terms:

- "Do not submit sensitive, confidential, or personal information to the Unpaid Services." A real description can be personal, so a key without billing is for invented stories only. Whether the project's key has billing has not been checked yet.
- Apps must not be directed at people under 18. The website says so, but does not check.
- The services are for "professional or business purposes, not for consumer use". Whether a public website fits is a question for Google or a lawyer.
- Users in the European Economic Area, Switzerland and the United Kingdom need a paid account.

## Languages

English, Hindi and Hinglish were tested with the real model. Any other language is answered with a warning. The Hindi and Hinglish sentences are fixed translations of the catalogue's questions. The website shows the English original as well.

## Tests

`tests/test_extraction.py` uses prepared answers. `tests/conftest.py` makes sure that no test can reach Google, even with a key in `.env`.

The live check asks the real model. It needs a key and sends one request per case (more only if Google is overloaded), with invented people:

```bash
cd /c/dev/deadlock/backend
.venv/Scripts/python.exe -m live.check_gemini                     # 8 cases
.venv/Scripts/python.exe -m live.check_gemini hindi injection     # only these
```

The live check also uses the real item names, with fixed, invented stories. That is the only exception to `AI_REAL_CASES`.

## A complete example

Checked with the real model on 29 December 2026. Every fact is in the text.

> Delhi me hamare ghar me baadh aa gayi, mera adhar card aur pan card dono beh gaye. Adhar ki photocopy hai mere paas, aur adhar wala OTP mere phone pe aata hai. Meri umar 42 saal hai. Dono card wapas chahiye, kam se kam paise me.

| Found | From the words |
|---|---|
| Flood, in Delhi | "Delhi me hamare ghar me baadh aa gayi" |
| Aadhaar card and PAN card lost | "mera adhar card aur pan card dono beh gaye" |
| Photocopy of the Aadhaar card available | "Adhar ki photocopy hai mere paas" |
| Phone that receives Aadhaar OTPs available | "adhar wala OTP mere phone pe aata hai" |
| Age 42 | "Meri umar 42 saal hai" |
| Goals: both cards | "Dono card wapas chahiye" |
| Preference: lowest cost | "kam se kam paise me" |

Not in the text, so left open and asked: whether the person enrolled for Aadhaar, and how the PAN was issued.

## Known limits

- The same text can be understood slightly differently next time. The plan for the same confirmed answers is always the same.
- There is no entry for a photo or scan of a document on a phone, or for access to an email address. Both are reported as "not covered" instead of being counted as something else.
- A quote with a different spelling than in the text is rejected, and the suggestion is shown as unclear.
