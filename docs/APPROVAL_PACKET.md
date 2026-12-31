# Approval packet: which rules can go live

For the project owner. Sources last read: 29 to 31 December 2026.

**The 2 rules of group 1 were approved by Parrv Jain on 31 December 2026.** No other rule is verified. An AI assistant read the official pages. A person decides about each rule, and only then may it enter a plan. This is the short version. Every quote, condition and limit is in the [verification packet](VERIFICATION_PACKET.md) and in [OPEN_RULES.md](OPEN_RULES.md).

| Group | Rules | What you do |
|---|---|---|
| [1. Approved](#1-approved) | 2 | Nothing. They are in use |
| [2. Official information is missing](#2-official-information-is-missing) | 3 waiting, 23 drafts | Accept a labelled estimate, or ask the office |
| [3. Official sources contradict each other](#3-official-sources-contradict-each-other) | 5 waiting, 2 drafts | Ask the office which one counts |
| [4. Ruled out](#4-ruled-out) | 2 | Nothing. They are never offered |

Each rule is in one group only, the one with its most serious problem. 35 rules can become plans one day: 2 are verified, 8 await review and 25 are drafts.

## What an approval makes possible

These results come from the planner, in a test that simulates the approval.

| You approve | A person can plan |
|---|---|
| The 2 rules of group 1 (today) | **Fire, scans survived online:** Aadhaar card and e-Aadhaar in up to 30 days, Rs 75, no office visit. PAN card and licence stay on hold |
| Also the 8 that await review | **Flood, only a phone left:** Aadhaar card and e-Aadhaar in 31 days, Rs 150. **The helpline does not help:** card in 62 days, Rs 190 |

The most useful next step after group 1 is a way back to a forgotten Aadhaar number, because both rules of group 1 need the number, the enrolment slip or a copy. That is `aadhaar_retrieve_by_phone`, in group 2.

## Four things that are not the same

The rules keep these apart, and so should your check.

| | Gives | Does not give |
|---|---|---|
| Aadhaar **number**, known | Ordering a PVC card with any mobile | Downloading the e-Aadhaar, which also needs the linked mobile |
| **Linked mobile** | One-time passwords from UIDAI | The number itself, until you retrieve it |
| **e-Aadhaar** | A digital copy that UIDAI calls equally valid | The physical card |
| **Aadhaar card** (PVC) | The physical card, by post to the recorded address | A new address or a new mobile number |

All rules in group 1 replace papers of someone who **already has** an Aadhaar. First enrolment is a different procedure and has its own rules.

## 1. Approved

### `aadhaar_download`: download the e-Aadhaar

| | |
|---|---|
| Official page | [myAadhaar download](https://myaadhaar.uidai.gov.in/genricDownloadAadhaar), [My Aadhaar, UIDAI](https://uidai.gov.in/en/my-aadhaar) |
| Evidence | "Download Aadhaar Get your Aadhaar instantly Mobile OTP is required Free" |
| Needs | The linked mobile number, **and** one of: Aadhaar number, enrolment slip, card, copy of the card |
| Who, where | Anyone enrolled before. All of India |
| Fee, time, visits | Free (official). Immediate, the same day (official). No visit (our reading: the service is online) |
| Uncertain | Nothing material |
| Last read | 29 December 2026. Approved by a person: 31 December 2026 |

Decision: **approved**. Name: Parrv Jain. Date: 31 December 2026

### `aadhaar_order_pvc_card`: order an Aadhaar PVC card

| | |
|---|---|
| Official page | [Order page](https://myaadhaarbeta.uidai.gov.in/pvc/en), [UIDAI questions and answers](https://uidai.gov.in/en/enrolment-and-update) |
| Evidence | "75 Fee Up to 30 days", and "you can order PVC card by providing any mobile number to receive OTP" |
| Needs | One of: Aadhaar number, enrolment slip with all 28 digits, e-Aadhaar, copy of the card. **And** any working mobile number |
| Who, where | Anyone enrolled before who can receive post at the address in the Aadhaar record. All of India |
| Fee, time, visits | Rs 75 (official). Up to 30 days (official). No visit (our reading) |
| Settled | Rs 75: the order page, where you pay, and the My Aadhaar page both say so. The Rs 50 in one older answer is out of date. The charter names 10 working days as normal, so 30 is the careful figure |
| Last read | 29 December 2026. Approved by a person: 31 December 2026 |

Decision: **approved**. Name: Parrv Jain. Date: 31 December 2026

**A stated time is a service standard, not a promise.** The app says so beside every plan.

## 2. Official information is missing

### Waiting for review: the missing point is small

| Rule | Official | Not stated anywhere | How to settle it |
|---|---|---|---|
| `aadhaar_retrieve_number` | Free, online, needs the linked mobile | How long the SMS takes (we estimate 1 day) | Accept the estimate, or ask 1947 |
| `aadhaar_retrieve_by_phone` | Free, by phone, two calls to 1947 | Which details the helpline asks for, how long it takes | Call 1947 once and ask |
| `digilocker_verified_account` | Free, needs the number and the linked mobile | How long verification takes, which other IDs are accepted | Ask DigiLocker support |

### Drafts: they cannot be approved yet

| Document | Rules | Confirmed officially | Missing | Ask |
|---|---|---|---|---|
| PAN card, e-PAN | `pan_reprint_protean`, `pan_reprint_utiitsl`, `pan_download_utiitsl`, `pan_new_card_same_number` | Reprint: Rs 50 in India, Rs 959 abroad, and [Protean](https://tinpan.proteantech.in/faqs/pan/faq-pan-reqfornewpan.html) asks for no form and no papers | **Time.** Not on any service page. Protean's undated blog articles range from "a few days" to "a few weeks" and are not used | Protean, UTIITSL |
| Voter ID, e-EPIC | `voter_id_replacement`, `voter_id_download` | Form 8 with an FIR or police report. **New:** [Delhi's Chief Electoral Officer](https://ceodelhi.gov.in/PDFFolder/2021/e-epicfaqs.pdf) explains the e-EPIC for people who lost the card: find the number in the electoral roll, or pass a face check if the mobile is not registered | Fee and time of both | Chief Electoral Officer, Delhi |
| Police reports | `police_lost_report_online`, `police_theft_fir_online` | The Lost Report is online, needs no enquiry and comes at once. Theft needs an e-FIR instead | Whether the Lost Report is free, and whether it covers fire and flood. Time of an FIR | Delhi Police |
| Birth certificate, SDM order | 7 rules | Offices and most papers | Fees, times, named proofs | MCD 155305, NDMC, SDM |
| School certificate and marksheet (CBSE) | 3 rules | The procedure | Current fee, whether an affidavit is needed | CBSE |
| Ration card | `ration_card_download`, `ration_card_new` | The procedure | Fee, time of the download | Food department |
| Bank passbook (SBI) | `bank_passbook_duplicate_sbi` | Rs 100 plus GST | Accepted proof, time | The branch |
| Disaster relief | `disaster_relief_house_damage_delhi` | Only a draft plan of 2014-15 | A current scheme | Delhi Disaster Management Authority |
| Digital driving licence | `driving_licence_digital` | The digital record exists | See the open questions in [OPEN_RULES.md](OPEN_RULES.md) | DigiLocker support |

The exact questions to ask are in the [research report](RULE_RESEARCH.md#questions-to-ask).

## 3. Official sources contradict each other

| Rule | Contradiction | The rule uses |
|---|---|---|
| `aadhaar_print_at_centre` | Rs 30 or Rs 40. One answer asks for no Aadhaar number, two others do. Nobody says whether the printout is masked | Rs 40, and the printout never counts as knowing the number |
| `aadhaar_update_mobile` | 7, 30, or 30 to 90 days | 30 days |
| `aadhaar_enrol_adult` | 90 or 180 days for the number | 180, plus 30 for the letter |
| `aadhaar_enrol_child_under_5`, `aadhaar_enrol_child_5_to_17` | 30 days, or 180 on a page that names no age | 30, plus 30 for the letter |
| `driving_licence_duplicate_delhi`, `driving_licence_duplicate_delhi_transport` (drafts) | Address proof: asked for on the current page, waived in the guidelines of 2012. The page wants an "FIR/NCR" and never mentions the online Lost Report. The three days come from 2015 | Address proof and FIR or NCR are needed. **Draft until the Transport Department answers** |

## 4. Ruled out

| Rule | Why it is not a way back |
|---|---|
| `aadhaar_enrol_again` | UIDAI rejects a second enrolment. A lost card is replaced from the existing record |
| `pan_instant_epan_for_lost_card` | Only for people who never had a PAN |

## How to approve

Tell Claude Code the exact rule IDs and the name to record, for example "I compared `aadhaar_download` with its sources and approve it, verified by ...". Or do it yourself with the five steps in the [verification packet](VERIFICATION_PACKET.md#how-to-verify-a-rule). A verification expires after 90 days by default.

Pages that could not be read: UIDAI's enrolment handbook (the file does not download), the voters' portal behind its sign-in, and those listed in the [research report](RULE_RESEARCH.md#sources-that-could-not-be-used).
