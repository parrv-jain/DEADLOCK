# Research report: recovery rules for Delhi

Research and access date: 29 December 2026, with a [follow-up on 31 December](#follow-up-of-31-december-2026). Phase 4 of the [development plan](../DEVELOPMENT_PLAN.md).

To decide on rules, start with the short [approval packet](APPROVAL_PACKET.md).

**Two rules are verified:** `aadhaar_download` and `aadhaar_order_pvc_card`, approved by Parrv Jain on 31 December 2026. All others are not. An AI assistant read the official pages, quoted them and wrote the rules. A person has to compare each rule with its sources before it can enter a plan. For that, use the [verification packet](VERIFICATION_PACKET.md) for the rules that still await approval, and [OPEN_RULES.md](OPEN_RULES.md) for all others.

## Result

37 routes were examined: 2 are verified, 8 await review, 25 are drafts with named open questions, and 2 were ruled out.

| Document | Routes | Awaiting review | Draft | Ruled out | What is missing |
|---|---|---|---|---|---|
| Aadhaar card, e-Aadhaar, number, linked mobile | 10 | 9 | 0 | 1 | 2 can be approved now, 7 need one answer first |
| Driving licence | 3 | 0 | 3 | 0 | Accepted police report, address proof, time, visits |
| DigiLocker account | 1 | 1 | 0 | 0 | How long it takes |
| PAN card, e-PAN | 5 | 0 | 4 | 1 | Processing and delivery time |
| Voter ID, e-EPIC | 2 | 0 | 2 | 0 | Fee and time |
| Birth certificate, SDM order | 7 | 0 | 7 | 0 | Fees, times and named documents |
| School certificate | 3 | 0 | 3 | 0 | Current fee, whether an affidavit is still needed |
| Ration card | 2 | 0 | 2 | 0 | Fee, and time of the download |
| Police reports | 2 | 0 | 2 | 0 | Whether the Lost Report is free, time of an FIR |
| Bank passbook (SBI) | 1 | 0 | 1 | 0 | Identity proof and time |
| Disaster relief | 1 | 0 | 1 | 0 | A current scheme |
| Passport | 0 | 0 | 0 | 0 | The official instructions could not be read |

## Final review of the 12 proposed rules

After the first round, 12 rules were proposed. A stricter review graded them and corrected several.

| Grade | Meaning | Rules |
|---|---|---|
| **A** (2) | Approved on 31 December 2026 | `aadhaar_download`, `aadhaar_order_pvc_card` |
| **B** (8) | Needs a further official answer | `aadhaar_retrieve_number`, `aadhaar_retrieve_by_phone`, `aadhaar_print_at_centre`, `aadhaar_update_mobile`, `aadhaar_enrol_adult`, `aadhaar_enrol_child_under_5`, `aadhaar_enrol_child_5_to_17`, `digilocker_verified_account` |
| **C** (2) | Cannot be approved now, back to draft | `driving_licence_duplicate_delhi`, `driving_licence_duplicate_delhi_transport` |

The program enforces part of this: grade A is refused if the fee or time is an estimate or a point is still open, and grade C has to be a draft.

### 1. UIDAI's times

The different figures mostly belong to different services, ages and stages.

| Service | Official statements | The rule counts |
|---|---|---|
| Number for a child, 0 to 18 | 30 days ([FAQ](https://uidai.gov.in/en/enrolment-and-update), [Charter 2026](https://backend.uidai.gov.in/get/files/media/document/2026-11/UIDAI-Citizens-Charter-2026.pdf) 6.2). 180 days without an age ([enrolment page](https://uidai.gov.in/en/aadhaar-enrolment)) | 30 |
| Number for an adult | **Contradiction:** 180 days (FAQ, enrolment page), 90 days (Charter 6.2) | 180 |
| Aadhaar letter by post | 30 days after the number exists (Charter 6.3) | 30, added to the above |
| Update of a mobile number | 7 days for 95% (Charter 6.4). For updates of any kind: 30 days for 90%, or 30 to 90 days "depending on the type of update" (FAQ) | 30 |
| Other updates | Name 15 or 30, address and gender 21, date of birth 30, or 90 if it needs deactivation (Charter 6.4) | Not modelled |

**Corrected:** the enrolment rules left out the letter. An adult now takes 210 days instead of 180, a child 60 instead of 30. These sums are ours and labelled as estimates. The time for a mobile number stays at 30, longer than the 7 that UIDAI gives for exactly this service. The FAQ does not say which updates take up to 90 days, so the rule is grade B.

### 2. The Lost Report and the driving licence

| Question | Finding |
|---|---|
| Is it free? | **Not confirmed.** The [FAQ](https://lostfound.delhipolice.gov.in/LostApp/faq.pdf), the [form](https://lostfound.delhipolice.gov.in/LostApp/Index.aspx) and [Standing Order 430/2014](https://delhipolice.gov.in/doc/standing-order/430.pdf) name no fee, but none says "free" |
| Documents destroyed by fire or flood? | **Not confirmed.** Every page speaks of lost articles and documents |
| Lost at home? | **Not confirmed**, but likely. The form asks for a place in Delhi and has room for a house or flat |
| Does the Transport Department accept it? | **Not confirmed.** Its pages ask for an "FIR/NCR" and never mention the Lost Report |
| Visit or police enquiry? | Not for the report itself: "No enquiry or investigation is required to be conducted". An office may still ask for proof of identity |

Delhi Police says that the report can be used to get a duplicate, and its [charter](https://delhipolice.gov.in/doc/Citizen_Charter.pdf) says that an NCR for lost documents can be lodged online. That is the view of the police, not of the office that issues the licence.

**Corrected:** the licence rules no longer accept a Lost Report. They ask for an FIR or an NCR, which is now an item of its own. Both rules are drafts again.

### 3. How current the licence sources are

- **Address proof.** The [2012 guidelines](https://transport.delhi.gov.in/sites/default/files/transport_data/Final+Guidelines+for+Driving+License.pdf) are still on the department's website. No page was found that replaces their list. They waive address proof if nothing changes, the [2015 charter](https://transport.delhi.gov.in/sites/default/files/2022-08/citizen_charter_2018_transport.pdf) does not list it, and the national [Form 2](https://parivahan.gov.in/sites/default/files/DownloadForm/cmvr/FORM-2.pdf) asks for it only for new licences and changes of address. The [current page](https://transport.delhi.gov.in/transport/duplicate-driving-licence) and FAQ want it. The rule still asks for it, until the office answers.
- **Three days.** The figure is in the department's charter "updated as on July, 2015", and in Delhi's [list of time limits](https://delhi.gov.in/sites/default/files/documents/EslaNotification%281%29_1.pdf), an undated scan whose file was made in March 2013. Nothing newer was found. It is an old service standard, not a current promise.
- **New since January 2026.** [G.S.R. 48(E)](https://transport.delhi.gov.in/sites/default/files/Transport/circulars-orders/morth_notification.pdf) changed rule 167 of the Central Motor Vehicles Rules. If an overdue traffic challan stays unsettled, the licensing authority does not process applications for that licence. The first version of the rule did not mention this.
- **Applying online.** A [national notification of 16 September 2022](https://transport.delhi.gov.in/sites/default/files/Transport/generic_multiple_files/notification_dated_06.09.2022.pdf), which replaced one of March 2021, lists duplicate licences among the online services that use Aadhaar authentication. People without Aadhaar prove their identity at the office. No page that could be read says whether Delhi completes a duplicate without any visit.
- The [Delhi Gazette of 14 September 2026](https://transport.delhi.gov.in/transport/delhi-gazette-transport-department-gnctd-dated-14092026) is listed by the department without a working file, so **its content is unknown**. Please look at it by hand.

### 4. The printout from an Aadhaar centre

**No official page says whether it shows all 12 digits.** UIDAI offers the printout to people who forgot their number, which suggests that it does. That is an inference. UIDAI defines a masked Aadhaar as one with only the last four digits visible, and offers it as a separate download.

| Step | Is the printout enough? |
|---|---|
| Order a PVC card, download the e-Aadhaar, open DigiLocker | No. These need the number or the enrolment number |
| Link a new mobile number at a centre | Accepted to point to the record. UIDAI says that no document is needed, and does not ask for the number |
| Proof of identity or address elsewhere | Not accepted, because no office page read mentions it |

**Corrected:** the printout is an item of its own and no longer counts as an e-Aadhaar or as knowing the number. The descriptions of the number, the copy and the e-Aadhaar now ask for all 12 digits. If a printout shows them, the person marks that they know the number.

### 5. Immediate steps

When the rules were reviewed, they still counted one day. After that the project owner approved the [scheduling design](SCHEDULING_PROPOSAL.md), and they now take 0 days: the result comes on the same day. The wording of the sources and the status of the rules did not change.

### Other corrections

- The PVC card is offered only to people who can receive post at the address in their Aadhaar record. After a flood or fire that is not a given, so the app now asks.
- The Lost Report form asks for a mobile number, although the FAQ calls it optional.
- For a child, UIDAI wants the Aadhaar numbers of both parents, unless the child lives with one of them.

## Questions to ask

Write down who answered, and when. An answer by phone helps to decide, but the rule still needs a source or a note about the call.

**Delhi Transport Department, zonal office** (or the headquarters at 5/9 Under Hill Road, 011-23994223)

1. I lost my Delhi driving licence. Your page asks for an "FIR/NCR". Do you accept the online Lost Report of Delhi Police, with its digital signature and LR number, instead of an FIR or an NCR from a police station?
2. If the licence was destroyed at home by fire or flood, which report do you need? Is a Lost Report enough, or something else, such as a fire brigade report?
3. Must the report mention the licence number? What if I do not know it?
4. My address has not changed. Do I still need proof of address? Which documents do you accept today, and is the list in the guidelines of 16 October 2012 still in use?
5. Can I apply for a duplicate completely online on Sarathi with Aadhaar? If not, for which step do I have to come, and how often?
6. Without Aadhaar, which papers do I bring, and to which office?
7. How many working days does a duplicate take today, and how does it reach me? Is that written down somewhere that I can cite?
8. Is the total fee still Rs 400? Is anything added online or for postage?
9. How do you check for unpaid challans under the new rule 167? Do I have to bring proof, with a private licence too?
10. For a transport licence: where do I get the challan clearance report, what does it cost, and how long does it take?

**Delhi Police** (Lost Report service)

1. Is a Lost Report free of charge from start to finish?
2. May I use it for documents destroyed by fire or flood, or lost at home?
3. Is a Lost Report the same as an NCR? If not, how do I get an NCR for lost documents?

**UIDAI, 1947**

1. If a centre prints my Aadhaar after a fingerprint scan because I forgot the number, does it show all 12 digits or a masked number?
2. Does a centre do this without the Aadhaar number, and is the charge Rs 30 or Rs 40?
3. How long does it take to link a new mobile number? Do I have to know my Aadhaar number?
4. How long does a first enrolment of an adult take today, 90 or 180 days? When does the letter arrive?
5. Which details does the executive ask for to find my enrolment number by phone? How quickly do I get the number, by phone and by SMS?

**DigiLocker support**

1. How long does verification with Aadhaar take? Which other government IDs are accepted, and do they give the same access?

## Method

1. Open the page or PDF of the responsible authority, or of the company it appointed (Protean and UTIITSL for PAN).
2. Copy the passage that a rule rests on, and record which parts of the rule it supports.
3. Compare the copied passages with the downloaded pages by script. 12 of 135 passages were compared by eye instead, because they are table cells or scanned pages: from the charters of CBSE, UIDAI and the Transport Department, and G.S.R. 48(E).
4. Write down every contradiction and every unanswered question, instead of choosing an answer.

News, blogs, agents, forums, search result snippets and AI answers were not used as evidence. Search was used only to find official pages. Other states were not researched.

A rule awaits review only if every requirement, fee, time and visit has a source or a labelled estimate with its reasoning, and no question is open. The program enforces this.

### Limits of the method

- Everything was read by an AI assistant. It can misread, which is why a person decides.
- Pages change. A verification expires after 90 days by default.
- Pages behind a sign-in were not opened, and no application was submitted.
- No office was called.

## Audit of the 19 earlier drafts

| Earlier rule | Finding | Now |
|---|---|---|
| `aadhaar_retrieve_number` | Fee and requirements were unknown, because only the link had been read | Awaiting review |
| `aadhaar_order_pvc_card` | Time was missing. Any mobile number works, not only a linked one | Verified |
| `aadhaar_enrol_adult` | Proof of date of birth is not needed for adults | Awaiting review |
| `aadhaar_enrol_child_under_5` | Official times differ by age. The letter was left out | Awaiting review |
| `driving_licence_duplicate_delhi` | Transport vehicles need one more paper, so it is now two rules. Police report, address proof and time are unconfirmed | Draft |
| `pan_reprint_protean`, `pan_reprint_utiitsl` | Aadhaar and a registered contact are now recorded where the form asks for them | Draft, time unknown |
| `pan_new_card_same_number` | The old form ended on 31 March 2026. Form CR-01 replaces it | Draft |
| `voter_id_replacement` | Form 8 confirmed. Fee and time are not stated | Draft |
| `birth_certificate_copy_ndmc` | Fee confirmed. Identity proof is not named | Draft |
| `birth_certificate_copy_mcd` | Outdated: old records now go through MCD's Central Record Room | Draft, rewritten |
| `birth_sdm_order` | Two official time limits: 21 and 30 days | Draft |
| `birth_register_late_mcd` | Now an online process | Draft, time unknown |
| `school_certificate_duplicate_cbse` | Comes from an archived bye-law. An online service exists since 2021 | Draft, second route added |
| `ration_card_download`, `ration_card_new` | Confirmed, but no fee is stated | Draft |
| `police_lost_report_online` | Not for theft. The result is immediate. Nothing says that it is free | Draft |
| `bank_passbook_duplicate_sbi` | GST comes on top of Rs 100 | Draft |
| `disaster_relief_house_damage_delhi` | Only a draft plan from 2014-15 was found | Draft |

Missing alternatives that were added: the 1947 helpline, the printout at an Aadhaar centre, the e-Aadhaar, linking a new mobile, Aadhaar for ages 5 to 17, e-PAN from UTIITSL, e-EPIC, DigiLocker records, MCD's download and digitisation, late registration with NDMC, and the theft e-FIR.

Ruled out:

- **Enrolling again for Aadhaar.** UIDAI rejects a second enrolment.
- **Instant e-PAN after losing a PAN card.** It is only for people who were never given a PAN.

## Contradictions between official sources

| Subject | Sources say | The rule uses |
|---|---|---|
| Aadhaar printout at a centre | Rs 30 (FAQ), Rs 40 (Aadhaar Seva Kendra page) | The range. A plan counts Rs 40 |
| Aadhaar PVC card, fee | Rs 75 (order page and My Aadhaar page), Rs 50 (one older FAQ answer, out of date) | Rs 75 |
| Aadhaar PVC card, time | Up to 30 days (order page), 10 working days (Charter 2026) | 30 days |
| Linking a mobile, time | 7 days (charter), 30 days, or 30 to 90 days (FAQ, for updates in general) | 30 days |
| Enrolling a child, time | 180 days without an age (enrolment page), 30 days (FAQ and charter) | 30 days, plus 30 for the letter |
| Enrolling an adult, time | 180 days (FAQ, enrolment page), 90 days (charter) | 180 days, plus 30 for the letter |
| Duplicate licence, address proof | Needed (current page), waived or not listed (2012 guidelines, 2015 charter, Form 2) | Needed, open question |
| Lost Report, mobile number | Optional (FAQ), required (form) | Required |
| Duplicate licence, fee | Rs 200 + 200 (page), Rs 200 (FAQ) | Rs 400 |
| Duplicate licence, form | Form LLD (Delhi), Form 2 (national site) | Form LLD |
| NDMC birth certificate, fee | Rs 20 + 7 (NDMC), Rs 5 + 2 (Revenue Department) | Rs 27 |
| SDM order, time | 21 days (Revenue Department), 30 days (Delhi's list of time limits) | 30 days |
| PAN without proof or FIR | FIR asked for, then "good effort" processing without it | One of them is needed |
| CBSE duplicate | Affidavit and newspaper notice (bye-law), only Aadhaar (2025 charter) | Open question |

## Decisions about the model

- **A Lost Report, an NCR and an FIR are three different things.** They are separate items. For a duplicate licence only an FIR or NCR counts, because that is what the page says. For the voter ID a Lost Report is accepted, since Form 8 names an "FIR/Police report" and Delhi Police calls its form a "Police Report". That is a reading to confirm, in a rule that is a draft. For PAN it is not accepted, since the pages say only "FIR".
- **Paper and digital forms are different items.** An e-Aadhaar does not count as the card.
- **Only what shows all 12 digits counts as knowing the number**: the card, an unmasked copy or an e-Aadhaar. A printout from a centre does not. It is enough to link a mobile at a centre, which keeps the app from reporting a deadlock between number and mobile that does not exist.
- **Online does not mean without a visit.** Where no page speaks of visits, the number is an estimate and says why.
- **Free only if a source says so.** Otherwise the fee is unknown, and the rule stays a draft.
- **Immediate results** need a source that says so, and take 0 days: the same calendar day. Without one, a quick result is an estimate of at least 1 day.
- **Post** is part of the time only if the source says so. CBSE's two weeks end when the document is posted, so that time is incomplete and the rule stays a draft.
- **Fees that vary** are stored as a range. A plan counts the highest, so no plan is cheaper on paper than at the counter, and the total is marked as an estimate.

## Do the real rules contain a deadlock?

**None was found**, even when all drafts were counted as valid in six typical situations. Loops exist, for example between PAN card and driving licence, but something outside opens each of them. Some goals stay blocked because something is missing, which the app reports as such.

The demonstration with a genuine deadlock therefore stays in the invented country Examplia.

## Connected recoveries

| Situation | Before the approval | Today, with the two A rules | If the 8 waiting rules were approved, too |
|---|---|---|---|
| Fire, scans survived online | Leads | Aadhaar in 30 days for Rs 75. PAN and licence on hold | The same |
| Flood, only a phone left | Leads | Nothing: the Aadhaar number is missing | Card and e-Aadhaar in 31 days for Rs 150. Licence and voter ID on hold |
| Bag stolen, Aadhaar number not known | Leads | Nothing | Aadhaar card in 31 days for Rs 75. PAN and voter ID on hold |
| The helpline does not help | Leads | Nothing | Card in 62 days for Rs 190: printout, new mobile, number by SMS, card |
| Licence lost, Lost Report already filed | Leads | On hold | On hold |
| Outside Delhi | Leads | Nothing | Aadhaar card in 31 days for Rs 75 |

The last column is a simulation for tests. It shows that the rules fit together, not that they are correct.

## Sources that could not be used

| Source | Problem | What to check by hand |
|---|---|---|
| [Passport FAQ](https://services1.passportindia.gov.in/psp/FaqLostDamagedPassports) and [document advisor](https://www.passportindia.gov.in/psp/docAdvisor/reissuePassport) | The answers do not load | Papers, fee and police report for a lost passport |
| CBSE duplicate document portal (cbseit.in) | Error 503 | Current fee, and whether an affidavit is needed |
| [Voters' portal](https://voters.eci.gov.in/) | Empty without signing in | Fee and time of Form 8, steps for the e-EPIC |
| [Theft e-FIR](https://propertytheft.delhipolice.gov.in/) | The form redirects endlessly | What it asks for, and when the FIR is issued |
| NDMC online birth pages | Errors 403 and 404 | Whether certificates can be downloaded |
| Delhi Cantonment birth page | No details | The whole procedure |
| ceodelhi.gov.in FAQ about voter ID cards | Error 404. A FAQ about the e-EPIC opens, see the follow-up below | Fee for a replacement card |
| Current SBI service charges page | Error 404. The 30.09.2024 list still opens | Current charge |
| DigiLocker and road ministry circulars | Error 404 | Legal standing of digital licences |
| it.delhi.gov.in schedule of time limits | Scanned, without text | Time limits for licences and certificates |
| Delhi Gazette of 14 September 2026, Transport Department | Listed without a working file | Whether it concerns licences |
| Sarathi service details, Delhi's page on faceless services | Error 403, no answer | Whether a duplicate needs a visit |
| Older UIDAI circulars about printing Aadhaar | Not found | Whether the printout is masked |

## Rules closest to being ready

One answer each would make these ready for review:

- `pan_reprint_protean`: how long do reprint and delivery take?
- `pan_download_utiitsl`: how soon does the e-PAN arrive?
- `birth_register_late_mcd`: how long does registration take? (MCD helpline 155305)
- `birth_certificate_copy_ndmc`: which identity proof is needed?
- `ration_card_new`: is there a fee?
- `police_lost_report_online`: is it free, and is it meant for papers destroyed at home? This matters most, because the licence may depend on it.

Where an office gives a typical time but no page states it, record it as an estimate, with who said it and when.

## Follow-up of 31 December 2026

A second look at the open points. No rule changed its status, and the grades stay the same.

| Subject | Result |
|---|---|
| e-EPIC | **New source:** a [FAQ of Delhi's Chief Electoral Officer](https://ceodelhi.gov.in/PDFFolder/2021/e-epicfaqs.pdf) from 2021. Someone who lost the card can find the number in the electoral roll, and someone without a registered mobile can pass a face check. It names no fee and no time, so `voter_id_download` stays a draft |
| PAN reprint | [Protean's FAQ](https://tinpan.proteantech.in/faqs/pan/faq-pan-reqfornewpan.html) confirms Rs 50 and Rs 959, without a form or papers. Neither it nor UTIITSL's reprint page states a time. Protean's own undated articles contradict each other, from "a few days" to "a few weeks", so none is used |
| UIDAI | The FAQ and the page about its own centres still disagree on Rs 30 or Rs 40 for a printout. Nothing was found on the speed of the SMS, on the questions of the helpline, or on masked printouts. The enrolment handbook could not be downloaded |
| Lost Report | The FAQ was searched again for "fee", "free", "fire" and "flood". It says nothing about them |
| Voter ID card, fee | Only an old campaign in another state names an amount. Not used |

## Later research

Passport, boards other than CBSE, banks other than SBI, the Delhi Cantonment area, current disaster relief, and other states. A new state needs a new value for `jurisdiction` in `rules/models.py` and its own rule files. The planner needs no change.

## Official sources read

- **UIDAI:** [enrolment and update FAQ](https://uidai.gov.in/en/enrolment-and-update), [My Aadhaar](https://uidai.gov.in/en/my-aadhaar), [Aadhaar enrolment](https://uidai.gov.in/en/aadhaar-enrolment), [Aadhaar Seva Kendra](https://uidai.gov.in/en/aadhaar-seva-kendra), [download](https://myaadhaar.uidai.gov.in/genricDownloadAadhaar), [PVC order page](https://myaadhaarbeta.uidai.gov.in/pvc/en), [Citizen's Charter 2026](https://backend.uidai.gov.in/get/files/media/document/2026-11/UIDAI-Citizens-Charter-2026.pdf), [accepted documents](https://backend.uidai.gov.in/get/files/media/document/2026-06/List_of_Supporting_Document_for_Aadhaar_Enrolment_and_Update_1.pdf)
- **PAN:** [Protean reprint form](https://onlineservices.proteantech.in/paam/ReprintEPan.html), [its guidelines](https://tinpan.proteantech.in/downloads/GUIDELINES_FOR_REPRINT_OF_PAN_CARD_THROUGH_SEPARATE_ONLINE_LINK.pdf), [reprint and correction FAQ](https://tinpan.proteantech.in/faqs/pan/faq-pan-reqfornewpan.html), [general FAQ](https://tinpan.proteantech.in/faqs/pan/faq-pan-general.html), [correction instructions](https://tinpan.proteantech.in/services/pan/instructionscorr.html), [UTIITSL reprint](https://www.pan.utiitsl.com/PAN_ONLINE/reprintHome), [UTIITSL e-PAN](https://www.pan.utiitsl.com/PAN_ONLINE/ePANCardHome), [Form CR-01](https://www.pan.utiitsl.com/downloadFile?FileName=PAN%20CR%20Instruction%20-%20Individuals.pdf), [Income Tax Department e-PAN FAQ](https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-01/FAQ%20on%20e-PAN.pdf)
- **Election Commission:** [Form 8 guidelines](https://voters.eci.gov.in/guidelines/Form-8_en.pdf), [services](https://www.eci.gov.in/voters-services-portal), [e-EPIC, earlier website](https://old.eci.gov.in/e-epic/)
- **Delhi Transport Department:** [duplicate licence](https://transport.delhi.gov.in/transport/duplicate-driving-licence), [FAQ](https://transport.delhi.gov.in/transport/frequently-asked-questions), [guidelines of 2012](https://transport.delhi.gov.in/sites/default/files/transport_data/Final+Guidelines+for+Driving+License.pdf)
- **Delhi Police:** [Citizen's Charter](https://delhipolice.gov.in/doc/Citizen_Charter.pdf), [Lost Report FAQ](https://lostfound.delhipolice.gov.in/LostApp/faq.pdf), [theft e-FIR](https://propertytheft.delhipolice.gov.in/)
- **Birth records:** [MCD](https://rbd.mcdonline.nic.in/rbd/web/citizen/info), [MCD manual](https://mcdonline.nic.in/rbd/web/citizen/hospital/downloadRBDdocuments/rbdusercitmanual), [MCD procedure](https://mcdonline.nic.in/rbd/web/citizen/hospital/downloadRBDdocuments/rbdsop), [NDMC FAQ](https://www.ndmc.gov.in/faq/birth_death_faqs.aspx), [Revenue Department](https://revenue.delhi.gov.in/revenue/issue-orders-delayed-registration-birthdeath)
- **CBSE:** [charter 2025](https://www.cbse.gov.in/cbsenew/documents/Final_Citizen_Charter_09062025.pdf), [online service](https://www.cbse.gov.in/cbsenew/documents/Press%20Release%2025.06.2021%20DADS.pdf), [fees 2016](https://www.cbse.gov.in/cbsenew/correction/notice%20of%20fee%20revision_2016.pdf), [bye-law](https://www.cbse.gov.in/cbsenew/Exambylaws_archive/CERTIFICATION.pdf)
- **Others:** [ration card](https://fsd.delhi.gov.in/fs/ration-card), [DigiLocker FAQ](https://www.digilocker.gov.in/web/about/faq), [SBI rules](https://sbi.bank.in/web/personal-banking/accounts/saving-account/savings-bank-rulesabridged), [SBI charges](https://sbi.bank.in/documents/16012/76239/Annexure+30.09.2024.pdf/9b8f03ee-8845-de32-906b-df3dd5bb58e9?t=1731073566326), [Delhi's list of time limits](https://delhi.gov.in/sites/default/files/documents/EslaNotification%281%29_1.pdf), [disaster plan, draft](https://ddma.delhi.gov.in/sites/default/files/ddma/universal/delhi_draft_state_plan_09042015_part_iii.pdf)
