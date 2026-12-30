# Verification packet

Generated from the rule files by `python -m app.rules.packet`. Do not edit it by hand.

**Nobody has verified a rule listed here.** The pages were read and quoted by an AI assistant. A rule enters a plan only after a person has compared it with its sources.

## What the grades mean

- **A, ready for your approval.** No material question is open.
- **B, confirm first.** Almost complete. The named points need an official answer.
- **C, cannot be approved now.** Too much is unconfirmed. These rules are drafts.

The questions to ask each office are in the [research report](RULE_RESEARCH.md#questions-to-ask). All other rules are in [OPEN_RULES.md](OPEN_RULES.md).

## How to verify a rule

1. Open each source and find the quoted passage. `[...]` marks text left out.
2. Compare every line of the table. Read what is uncertain as well.
3. In the rule file, set `checked_on` for every source, put your name in `verified_by` and change `status` to `verified`.
4. Add the rule's ID to `APPROVED` in `backend/tests/test_real_rules.py`. This second step keeps a rule from being verified by accident.
5. Run `python -m app.rules`, then this command again.

If a source has changed, correct the rule or set it back to `draft`.

## Overview

| Grade | Rule | Gives | Fee | Time | Visits |
|---|---|---|---|---|---|
| **A** | [`aadhaar_download`](#aadhaar_download) | e-Aadhaar (download) | free | immediate | 0\* |
| **A** | [`aadhaar_order_pvc_card`](#aadhaar_order_pvc_card) | Aadhaar card | Rs 75 | 30 days | 0\* |
| **B** | [`aadhaar_retrieve_number`](#aadhaar_retrieve_number) | You know your Aadhaar number | free | 1 day\* | 0\* |
| **B** | [`aadhaar_retrieve_by_phone`](#aadhaar_retrieve_by_phone) | You know your Aadhaar number | free | 1 day\* | 0\* |
| **B** | [`aadhaar_print_at_centre`](#aadhaar_print_at_centre) | Aadhaar printout from a centre | Rs 30 to Rs 40 | 1 day\* | 1\* |
| **B** | [`aadhaar_update_mobile`](#aadhaar_update_mobile) | Mobile number that receives Aadhaar OTPs | Rs 75 | 30 days | 1\* |
| **B** | [`aadhaar_enrol_adult`](#aadhaar_enrol_adult) | Aadhaar card | free | 210 days including the post\* | 1\* |
| **B** | [`aadhaar_enrol_child_under_5`](#aadhaar_enrol_child_under_5) | Aadhaar card | free | 60 days including the post\* | 1\* |
| **B** | [`aadhaar_enrol_child_5_to_17`](#aadhaar_enrol_child_5_to_17) | Aadhaar card | free | 60 days including the post\* | 1\* |
| **B** | [`digilocker_verified_account`](#digilocker_verified_account) | DigiLocker account verified with Aadhaar | free | 1 day\* | 0\* |
| **C** | [`driving_licence_duplicate_delhi`](#driving_licence_duplicate_delhi) | Driving licence | Rs 400 | 3 days\* | 1\* |
| **C** | [`driving_licence_duplicate_delhi_transport`](#driving_licence_duplicate_delhi_transport) | Driving licence | Rs 400 | 3 days\* | 1\* |

\* our estimate, not stated by a source

## A: Ready for your approval (2)

No material question is open.

<a id="aadhaar_download"></a>

### Download the e-Aadhaar

| `aadhaar_download` | |
|---|---|
| Gives | e-Aadhaar (download) |
| Authority | Unique Identification Authority of India |
| Office | UIDAI (online). How: online at <https://myaadhaar.uidai.gov.in/genricDownloadAadhaar> |
| Area | All of India |
| Who it is for | Has this person ever enrolled for Aadhaar?: yes |
| Must have | Receive the one-time password: Mobile number that receives Aadhaar OTPs |
| One of each | Identify your Aadhaar record: You know your Aadhaar number / Aadhaar enrolment slip or enrolment number (EID) / Aadhaar card / Copy of Aadhaar card (any 1) |
| Fee | free (stated by the source) |
| Time | immediate (stated by the source). A plan counts it as the same day. |
| Visits | 0 (our estimate). Everything happens online. The page names no visit. |
| Sources disagree | No |
| Still uncertain | Nothing material |
| Limits | Without a linked mobile number, use an Aadhaar centre or order the PVC card.<br>Do not choose "Masked Aadhaar" if you need the number later. It shows only the last four digits. |
| Unverified rules that give what is needed, if the person does not have it | Identify your Aadhaar record: `aadhaar_retrieve_number` (B), `aadhaar_retrieve_by_phone` (B), `aadhaar_order_pvc_card` (A), `aadhaar_enrol_adult` (B), `aadhaar_enrol_child_under_5` (B), `aadhaar_enrol_child_5_to_17` (B)<br>Receive the one-time password: `aadhaar_update_mobile` (B) |

Sources:

1. [My Aadhaar, UIDAI](https://uidai.gov.in/en/my-aadhaar), Download or Order Card (supports result, eligibility, requires, fee, duration; read 2026-12-29)
   > Download Aadhaar Get your Aadhaar instantly Mobile OTP is required Free
2. [eAadhaar Download, myAadhaar](https://myaadhaar.uidai.gov.in/genricDownloadAadhaar), Form and frequently asked questions (supports result, requires, procedure; read 2026-12-29)
   > Select 12 digit Aadhaar Number /16 digit Virtual ID (VID) Number / 28 digit Enrolment ID (EID) Number / 28 digit Service ID (SID) Number. [...] As per Aadhaar Act, e-Aadhaar is equally valid like Physical Copy of Aadhaar for all purposes.

**Recommendation: A.** Requirements, fee and time are all stated on current UIDAI pages, and they agree. "No visit" follows from the service being online.

Your decision: ____________ Name: ____________ Date: ____________

<a id="aadhaar_order_pvc_card"></a>

### Order an Aadhaar PVC card

| `aadhaar_order_pvc_card` | |
|---|---|
| Gives | Aadhaar card |
| Authority | Unique Identification Authority of India |
| Office | UIDAI (online, delivered by post). How: online at <https://myaadhaar.uidai.gov.in/genricPVC> |
| Area | All of India |
| Who it is for | Has this person ever enrolled for Aadhaar?: yes<br>Can you receive post at the address in your Aadhaar record?: yes |
| Must have | No single item |
| One of each | Identify your Aadhaar record: You know your Aadhaar number / Aadhaar enrolment slip or enrolment number (EID) / e-Aadhaar (download) / Copy of Aadhaar card (any 1)<br>Receive the one-time password: Any mobile number that can receive messages / Mobile number that receives Aadhaar OTPs (any 1) |
| Fee | Rs 75 (stated by the source) |
| Time | 30 days (stated by the source). The order page says up to 30 days. UIDAI's Citizen's Charter names 10 working days as the normal time. |
| Visits | 0 (our estimate). The order is online and the card comes by post. |
| Sources disagree | UIDAI's order page and My Aadhaar page say Rs 75. An older FAQ answer still says Rs 50. The rule follows the page where you pay.<br>The order page gives a limit, up to 30 days. The Citizen's Charter 2026 gives a normal time, 10 working days for 95% of orders. Both can be true. The rule counts 30. |
| Still uncertain | Nothing material |
| Limits | The card goes by post to the address in your Aadhaar record. Order it only if you can receive post there.<br>With an enrolment number, you need all 28 digits, including the date and time on the slip. |
| Unverified rules that give what is needed, if the person does not have it | Identify your Aadhaar record: `aadhaar_retrieve_number` (B), `aadhaar_retrieve_by_phone` (B), `aadhaar_download` (A)<br>Receive the one-time password: `aadhaar_update_mobile` (B) |

Sources:

1. [Enrolment and Update, frequently asked questions, UIDAI](https://uidai.gov.in/en/enrolment-and-update), Aadhaar letter not received or lost (supports result, eligibility, requires, procedure; read 2026-12-29)
   > You may also order Aadhaar PVC card from https://myaadhaar.uidai.gov.in/genricPVC by providing Aadhaar number or Enrolment ID along with date and timestamp. This service can be availed of even if your mobile number is not linked with your Aadhaar. In such case, you can order PVC card by providing any mobile number to receive OTP for verification. The PVC card will be dispatched to the address which was provided at the time of enrolment.
2. [Order Aadhaar PVC Card, myAadhaar (beta)](https://myaadhaarbeta.uidai.gov.in/pvc/en), Top of the page (supports fee, duration; read 2026-12-29)
   > 75 Fee Up to 30 days
3. [My Aadhaar, UIDAI](https://uidai.gov.in/en/my-aadhaar), Download or Order Card (supports fee, requires; read 2026-12-29)
   > Order Online PVC card Durable, easy-to-carry mode of Aadhaar Mobile OTP is required ₹ 75 fee
4. [Citizen's Charter 2026, UIDAI](https://backend.uidai.gov.in/get/files/media/document/2026-11/UIDAI-Citizens-Charter-2026.pdf), 6.3, item 3 (table) (supports result, duration; read 2026-12-29)
   > On receipt of successful request from the Aadhaar Number Holder, Aadhaar PVC card is delivered normally within 10 working days (excluding day of raising request) through Speed post services of India Post at the address registered with UIDAI.

**Recommendation: A.** Requirements, fee and time are stated on current UIDAI pages. Where values differ, a plan counts the higher fee and the longer time. It is offered only to people who can receive post at the address in their record.

Your decision: ____________ Name: ____________ Date: ____________

## B: Confirm first (8)

Almost complete. The named points need an official answer.

<a id="aadhaar_retrieve_number"></a>

### Retrieve a lost Aadhaar number online

| `aadhaar_retrieve_number` | |
|---|---|
| Gives | You know your Aadhaar number |
| Authority | Unique Identification Authority of India |
| Office | UIDAI (online). How: online at <https://myaadhaar.uidai.gov.in/retrieve-eid-uid> |
| Area | All of India |
| Who it is for | Has this person ever enrolled for Aadhaar?: yes |
| Must have | Receive the one-time password: Mobile number that receives Aadhaar OTPs |
| One of each | No choice |
| Fee | free (stated by the source) |
| Time | 1 day (our estimate). The number is sent by SMS after the one-time password. UIDAI states no waiting time. |
| Visits | 0 (our estimate). Everything happens online. The page names no visit. |
| Sources disagree | No |
| Still uncertain | UIDAI states no waiting time. The one day is our estimate. Please accept it, or ask 1947 how long the SMS takes.<br>The page mentions a linked email address too, but says that the number is sent to the mobile. This rule asks for the mobile.<br>The new test version of the service also asks for the date of birth. |
| Limits | Your mobile number must already be linked with Aadhaar. |
| Unverified rules that give what is needed, if the person does not have it | Receive the one-time password: `aadhaar_update_mobile` (B) |

Sources:

1. [Enrolment and Update, frequently asked questions, UIDAI](https://uidai.gov.in/en/enrolment-and-update), Lost or forgotten Aadhaar number, online (supports result, eligibility, requires, fee, procedure; read 2026-12-29)
   > enter full name as in Aadhaar, mobile number/email linked with Aadhaar and Captcha, followed by OTP. After mobile OTP based authentication, the Aadhaar number/EID as per request will be sent through SMS to the linked mobile number. This service is free of cost.

**Recommendation: B.** Requirements and fee are official. Only the time is our own estimate, which you can accept or have confirmed.

Your decision: ____________ Name: ____________ Date: ____________

<a id="aadhaar_retrieve_by_phone"></a>

### Find a lost Aadhaar number by calling 1947

| `aadhaar_retrieve_by_phone` | |
|---|---|
| Gives | You know your Aadhaar number |
| Authority | Unique Identification Authority of India |
| Office | UIDAI helpline 1947. How: phone |
| Area | All of India |
| Who it is for | Has this person ever enrolled for Aadhaar?: yes |
| Must have | Nothing |
| One of each | No choice |
| Fee | free (stated by the source) |
| Time | 1 day (our estimate). Both steps are phone calls. UIDAI states no waiting time. |
| Visits | 0 (our estimate). Both steps are phone calls. |
| Sources disagree | No |
| Still uncertain | UIDAI does not say which details the executive asks for. If someone cannot answer them, the route fails. Please call 1947 and ask for the list.<br>UIDAI states no waiting time for either call. The one day is our estimate. |
| Limits | It works only if the details you give match your enrolment. |
| Unverified rules that give what is needed, if the person does not have it | None |

Sources:

1. [Enrolment and Update, frequently asked questions, UIDAI](https://uidai.gov.in/en/enrolment-and-update), Lost or forgotten Aadhaar number, option 2 (supports result, eligibility, requires, fee, procedure; read 2026-12-29)
   > Stage 1 Call 1947 (Toll-free) Provide Demographics details required by the executive, as per your request If match is found EID will be provided on call by the executive. This service is free of cost. Stage 2 (IVRS) Call 1947 again. [...] Provide the available EID number of the Aadhaar generated enrolment to IVRS Provide Date of Birth and PIN code as per the Aadhaar generated enrolment to IVRS If match is found, IVRS shall communicate the Aadhaar number. This service is free of cost.

**Recommendation: B.** The details that the helpline asks for are not published, and the time is our own estimate.

Your decision: ____________ Name: ____________ Date: ____________

<a id="aadhaar_print_at_centre"></a>

### Get your Aadhaar printed at a centre, with a fingerprint or iris scan

| `aadhaar_print_at_centre` | |
|---|---|
| Gives | Aadhaar printout from a centre |
| Authority | Unique Identification Authority of India |
| Office | Aadhaar enrolment centre. How: in person |
| Area | All of India |
| Who it is for | Has this person ever enrolled for Aadhaar?: yes |
| Must have | Nothing |
| One of each | No choice |
| Fee | Rs 30 to Rs 40 (stated by the source). UIDAI states Rs 30 for enrolment centres and Rs 40 for its own Aadhaar Seva Kendras. |
| Time | 1 day (our estimate). The operator hands over the printout. UIDAI states no waiting time. |
| Visits | 1 (our estimate). The holder must come in person for the scan. UIDAI does not say how many visits it takes. |
| Sources disagree | UIDAI's FAQ says Rs 30 and its Aadhaar Seva Kendra page says Rs 40. The rule records both, and a plan counts Rs 40.<br>The Aadhaar Seva Kendra page and another FAQ answer say that you must give the Aadhaar number. The answer about a forgotten number asks only for name, gender, district or PIN code, and the scan, at an enrolment centre. |
| Still uncertain | No official page says whether the printout shows all 12 digits or a masked number. UIDAI offers it as a way to find a forgotten number, which suggests all 12, but that is an inference. No later step therefore treats it as knowing the number. Please ask a centre or 1947.<br>Please confirm that a centre prints without the Aadhaar number, and whether the charge is Rs 30 or Rs 40.<br>UIDAI states no waiting time. The one day is our estimate. |
| Limits | It works only if the scan matches. If several records match, the operator asks for more details.<br>Look at the printout before you leave. If it shows only the last four digits, it is a masked copy and does not tell you your number. |
| Unverified rules that give what is needed, if the person does not have it | None |

Sources:

1. [Enrolment and Update, frequently asked questions, UIDAI](https://uidai.gov.in/en/enrolment-and-update), Lost or forgotten Aadhaar number, option 1 (supports result, eligibility, requires, fee, procedure; read 2026-12-29)
   > Provide the following mandatory information: Name, gender, district or PIN code as per the Aadhaar generated enrolment. [...] Please provide Biometric authentication using single fingerprint or single iris (RD device). If match is found, operator will provide printout of the e-Aadhaar letter. Operator can charge Rs.30/- for providing this service.
2. [Aadhaar Seva Kendra, UIDAI](https://uidai.gov.in/en/aadhaar-seva-kendra), Charges, item 4 (UIDAI's own centres) (supports fee; read 2026-12-29)
   > Download Aadhaar & Coloured Print: ₹40

**Recommendation: B.** Whether the number is shown in full, whether it must be known already, and the exact charge need confirmation.

Your decision: ____________ Name: ____________ Date: ____________

<a id="aadhaar_update_mobile"></a>

### Link a new mobile number with Aadhaar

| `aadhaar_update_mobile` | |
|---|---|
| Gives | Mobile number that receives Aadhaar OTPs |
| Authority | Unique Identification Authority of India |
| Office | Aadhaar enrolment centre, or a postman. How: in person |
| Area | All of India |
| Who it is for | Has this person ever enrolled for Aadhaar?: yes |
| Must have | The new mobile number: Any mobile number that can receive messages |
| One of each | Identify your Aadhaar record: You know your Aadhaar number / e-Aadhaar (download) / Aadhaar card / Copy of Aadhaar card / Aadhaar printout from a centre (any 1) |
| Fee | Rs 75 (stated by the source). Free if done together with a biometric update. |
| Time | 30 days (stated by the source). UIDAI's standard for updates of any kind, met for 90%. Its charter gives mobile numbers a shorter one, 7 days for 95%. A plan counts the longer. |
| Visits | 1 (our estimate). One trip to a centre. A postman can also do it. UIDAI does not say how many visits it takes. |
| Sources disagree | Three official times. The FAQ says 30 days for 90% of updates, and 30 to 90 days "depending on the type of update". The Citizen's Charter 2026 lists each type: a mobile number up to 7 days, a name, address or gender 15 to 30, and 90 only for a date of birth that needs deactivation. The rule counts 30, not 7. |
| Still uncertain | The FAQ does not say which updates take up to 90 days. The charter suggests that mobile numbers do not. Please confirm the time for a mobile number with 1947.<br>The page says that no document is needed, but not whether you must know your Aadhaar number. The rule asks for something that identifies your record, to be careful. A printout from a centre is accepted for this, although it may be masked. |
| Limits | None noted |
| Unverified rules that give what is needed, if the person does not have it | Identify your Aadhaar record: `aadhaar_retrieve_number` (B), `aadhaar_retrieve_by_phone` (B), `aadhaar_download` (A), `aadhaar_print_at_centre` (B), `aadhaar_order_pvc_card` (A), `aadhaar_enrol_adult` (B), `aadhaar_enrol_child_under_5` (B), `aadhaar_enrol_child_5_to_17` (B) |

Sources:

1. [Enrolment and Update, frequently asked questions, UIDAI](https://uidai.gov.in/en/enrolment-and-update), I have lost my mobile number (supports result, eligibility, requires, procedure; read 2026-12-29)
   > You can update your mobile number in Aadhaar by visiting any of the Aadhaar Enrolment Centre or through postman, for which no document or old mobile number is required. Mobile update is not permitted through online mode.
2. [Enrolment and Update, frequently asked questions, UIDAI](https://uidai.gov.in/en/enrolment-and-update), Time for an update (supports duration; read 2026-12-29)
   > Normally 90% of the update request is completed within 30 days. [...] Updating Aadhaar details typically takes 30 to 90 days, depending on the type of update and verification process.
3. [Citizen's Charter 2026, UIDAI](https://backend.uidai.gov.in/get/files/media/document/2026-11/UIDAI-Citizens-Charter-2026.pdf), 6.4, item 1 e (table) (supports duration; read 2026-12-29)
   > Change in mobile number/ email id Normally up to 7 days from the date of request.
4. [Aadhaar Seva Kendra, UIDAI](https://uidai.gov.in/en/aadhaar-seva-kendra), Charges, item 2 (supports fee; read 2026-12-29)
   > Demographic update: Update of enrolled name, gender, date of birth, address, mobile number or email address, or any combination of the same (i) If done at the same time with biometric update: Free (ii) If done separately: ₹75

**Recommendation: B.** Whether the Aadhaar number is needed is not stated, and the FAQ's time of up to 90 days is not limited to other updates.

Your decision: ____________ Name: ____________ Date: ____________

<a id="aadhaar_enrol_adult"></a>

### Enrol for Aadhaar for the first time (age 18 or above)

| `aadhaar_enrol_adult` | |
|---|---|
| Gives | Aadhaar card |
| Authority | Unique Identification Authority of India |
| Office | Aadhaar enrolment centre. How: in person |
| Area | All of India |
| Who it is for | Age in completed years: 18 or more<br>Has this person ever enrolled for Aadhaar?: no |
| Must have | No single item |
| One of each | Proof of identity: Passport / Voter ID card / e-EPIC (digital voter ID) / Driving licence / School board certificate (any 1)<br>Proof of address: Passport / Voter ID card / e-EPIC (digital voter ID) / Recent electricity bill / Recent water bill / Recent landline or broadband bill (any 1) |
| Fee | free (stated by the source) |
| Time | 210 days including the post (our estimate). Two stages, added up: up to 180 days until the number exists, then normally 30 days for the letter by post. UIDAI's charter gives 90 days for the first stage. |
| Visits | 1 (our estimate). Enrolment takes a photograph, fingerprints and iris scans at a centre. UIDAI does not count visits. |
| Sources disagree | For adults, the FAQ says up to 180 days, and the enrolment page also says 180. The Citizen's Charter 2026 says normally up to 90 days. All describe the same stage, so this is a real contradiction. The rule counts 180. |
| Still uncertain | Is the current time for adults 90 or 180 days? Please ask 1947. The rule keeps the longer time until then.<br>Please check the lists of identity and address proofs against the ticks in UIDAI's table. They were read by eye. |
| Limits | Only for people who have never enrolled. A second enrolment is rejected.<br>UIDAI accepts more documents than are listed here.<br>Without proof of date of birth, UIDAI records the date you declare. A document such as a passport, school board certificate or birth certificate makes it a verified date.<br>Ration cards are left out on purpose. UIDAI lists them, but not when the issuing authority says the document is not proof of identity or address, and the Delhi food department says exactly that.<br>Documents must be valid, in the applicant's name, and show the same name and date of birth.<br>Someone without these documents can enrol through the head of the family. That route is not included yet.<br>The letter comes by ordinary post without tracking. An e-Aadhaar can be downloaded once the number exists. |
| Unverified rules that give what is needed, if the person does not have it | Proof of identity: `driving_licence_duplicate_delhi` (C), `driving_licence_duplicate_delhi_transport` (C), `school_certificate_duplicate_cbse_online` (draft), `school_certificate_duplicate_cbse` (draft), `voter_id_replacement` (draft), `voter_id_download` (draft)<br>Proof of address: `voter_id_replacement` (draft), `voter_id_download` (draft) |

Sources:

1. [Aadhaar Enrolment, UIDAI](https://uidai.gov.in/en/aadhaar-enrolment) (supports result, eligibility, requires, fee; read 2026-12-29)
   > Submission of one valid Proof of Identity (PoI) document and one valid Proof of Address(PoA) document. [...] Aadhaar enrolment is free of cost.
2. [List of Acceptable Documents for Enrolment and Update, UIDAI](https://backend.uidai.gov.in/get/files/media/document/2026-06/List_of_Supporting_Document_for_Aadhaar_Enrolment_and_Update_1.pdf), List III, pages 6 and 7 (table with tick marks) (supports requires, eligibility; read 2026-12-29)
   > List III - Documents that may be presented to evidence Proof of Identity, Address, Relationship or Date of Birth for enrolment for Aadhaar Number of individual eighteen years and above of age
3. [Enrolment and Update, frequently asked questions, UIDAI](https://uidai.gov.in/en/enrolment-and-update), Time for enrolment, and date of birth (supports duration, requires; read 2026-12-29)
   > For Adults age 18+, normally up to 180 days from the date of enrolment. [...] If PDB document is not available, DOB can be recorded as declared or approximate.
4. [Citizen's Charter 2026, UIDAI](https://backend.uidai.gov.in/get/files/media/document/2026-11/UIDAI-Citizens-Charter-2026.pdf), 6.2, item 1 (table) (supports duration; read 2026-12-29)
   > For adults aged 18+, normally up to 90 days from the date of enrolment
5. [Citizen's Charter 2026, UIDAI](https://backend.uidai.gov.in/get/files/media/document/2026-11/UIDAI-Citizens-Charter-2026.pdf), 6.3, item 1 (table) (supports duration; read 2026-12-29)
   > Normally, within 30 days of Aadhaar Number generation/ update (except mobile & email update), Aadhaar letter is delivered through first class franking mode (untrackable) services of India Post at the address registered with UIDAI.

**Recommendation: B.** Two current official times for adults contradict each other, 90 and 180 days.

Your decision: ____________ Name: ____________ Date: ____________

<a id="aadhaar_enrol_child_under_5"></a>

### Enrol a child under 5 for Aadhaar through a parent

| `aadhaar_enrol_child_under_5` | |
|---|---|
| Gives | Aadhaar card |
| Authority | Unique Identification Authority of India |
| Office | Aadhaar enrolment centre. How: in person |
| Area | All of India |
| Who it is for | Age in completed years: 4 or less<br>Has this person ever enrolled for Aadhaar?: no |
| Must have | Proof of relationship and date of birth: Birth certificate<br>Head of family's Aadhaar: Aadhaar of both parents, or of the guardian |
| One of each | No choice |
| Fee | free (stated by the source) |
| Time | 60 days including the post (our estimate). Two stages, added up. Normally up to 30 days until the number exists, then normally 30 days for the letter by post. |
| Visits | 1 (our estimate). The child and a parent go to a centre together. UIDAI does not count visits. |
| Sources disagree | UIDAI's enrolment page gives a waiting time of 180 days without naming an age. Its FAQ and its Citizen's Charter 2026 name the age: up to 30 days for 0 to 18, and the longer time only for adults. The rule follows these two. |
| Still uncertain | The total of 60 days is our sum of two official stages. UIDAI states no total, and calls both times normal, not guaranteed. Please accept it, or ask 1947 how long it takes until the letter arrives. |
| Limits | A guardianship document or an NRI child's passport can replace the birth certificate. These are not modelled.<br>The letter comes by ordinary post without tracking. An e-Aadhaar can be downloaded once the number exists. |
| Unverified rules that give what is needed, if the person does not have it | Proof of relationship and date of birth: `birth_certificate_download_mcd` (draft), `birth_certificate_copy_mcd` (draft), `birth_certificate_digitise_mcd` (draft), `birth_certificate_copy_ndmc` (draft), `birth_register_late_mcd` (draft), `birth_register_late_ndmc` (draft) |

Sources:

1. [List of Acceptable Documents for Enrolment and Update, UIDAI](https://backend.uidai.gov.in/get/files/media/document/2026-06/List_of_Supporting_Document_for_Aadhaar_Enrolment_and_Update_1.pdf), List I, pages 2 and 3, notes (c) and (d) (supports result, eligibility, requires, procedure; read 2026-12-29)
   > Head of Family (HoF) based enrolment is mandatory for children below five years of age except for children in Child Care Institutions and foreign nationals [...] HoF must have a valid Aadhaar before performing HoF based enrolment [...] Aadhaar number of both the parents is required for HoF based enrolment. In case the child is living with only one parent or living with a legal guardian, the Aadhaar number of only such parent or legal guardian may be given [...] Biometric authentication by one of the parents or the legal guardian is mandatory
2. [Enrolment and Update, frequently asked questions, UIDAI](https://uidai.gov.in/en/enrolment-and-update), Time for enrolment (supports duration; read 2026-12-29)
   > For child age-group (0-18 yrs) Normally up to 30 days from the date of enrolment.
3. [Citizen's Charter 2026, UIDAI](https://backend.uidai.gov.in/get/files/media/document/2026-11/UIDAI-Citizens-Charter-2026.pdf), 6.2, item 1 (table) (supports duration; read 2026-12-29)
   > For age-group (0-18 yrs), normally up to 30 days from the date of enrolment
4. [Citizen's Charter 2026, UIDAI](https://backend.uidai.gov.in/get/files/media/document/2026-11/UIDAI-Citizens-Charter-2026.pdf), 6.3, item 1 (table) (supports duration; read 2026-12-29)
   > Normally, within 30 days of Aadhaar Number generation/ update (except mobile & email update), Aadhaar letter is delivered through first class franking mode (untrackable) services of India Post at the address registered with UIDAI.
5. [Aadhaar Enrolment, UIDAI](https://uidai.gov.in/en/aadhaar-enrolment) (supports fee; read 2026-12-29)
   > Aadhaar enrolment is free of cost.

**Recommendation: B.** The total time is our own sum, and the enrolment page still shows 180 days without naming an age.

Your decision: ____________ Name: ____________ Date: ____________

<a id="aadhaar_enrol_child_5_to_17"></a>

### Enrol a child aged 5 to 17 for Aadhaar through a parent

| `aadhaar_enrol_child_5_to_17` | |
|---|---|
| Gives | Aadhaar card |
| Authority | Unique Identification Authority of India |
| Office | Aadhaar enrolment centre. How: in person |
| Area | All of India |
| Who it is for | Age in completed years: 5 to 17<br>Has this person ever enrolled for Aadhaar?: no |
| Must have | Head of family's Aadhaar: Aadhaar of both parents, or of the guardian |
| One of each | Proof of relationship: Birth certificate / Passport (any 1) |
| Fee | free (stated by the source) |
| Time | 60 days including the post (our estimate). Two stages, added up. Normally up to 30 days until the number exists, then normally 30 days for the letter by post. |
| Visits | 1 (our estimate). The child and a parent go to a centre together. UIDAI does not count visits. |
| Sources disagree | UIDAI's enrolment page gives a waiting time of 180 days without naming an age. Its FAQ and its Citizen's Charter 2026 name the age: up to 30 days for 0 to 18, and the longer time only for adults. The rule follows these two. |
| Still uncertain | The total of 60 days is our sum of two official stages. UIDAI states no total, and calls both times normal, not guaranteed. Please accept it, or ask 1947 how long it takes until the letter arrives. |
| Limits | UIDAI accepts more documents than are listed here, such as a domicile or caste certificate.<br>A child without a parent's Aadhaar can enrol with documents alone. That route is not included yet.<br>The letter comes by ordinary post without tracking. An e-Aadhaar can be downloaded once the number exists. |
| Unverified rules that give what is needed, if the person does not have it | Proof of relationship: `birth_certificate_download_mcd` (draft), `birth_certificate_copy_mcd` (draft), `birth_certificate_digitise_mcd` (draft), `birth_certificate_copy_ndmc` (draft), `birth_register_late_mcd` (draft), `birth_register_late_ndmc` (draft) |

Sources:

1. [List of Acceptable Documents for Enrolment and Update, UIDAI](https://backend.uidai.gov.in/get/files/media/document/2026-06/List_of_Supporting_Document_for_Aadhaar_Enrolment_and_Update_1.pdf), List II, pages 4 and 5 (table with tick marks), notes (c) and (d) (supports result, eligibility, requires, procedure; read 2026-12-29)
   > Individuals aged 5 years and above and less than 18 years of age are encouraged to enrol through Head of Family based enrolment. However, if HoF or Proof of Relationship document is not available, such individual may enrol through document-based enrolment using PoI, PoA and PDB documents [...] Aadhaar number of both the parents is required for HoF based enrolment.
2. [Enrolment and Update, frequently asked questions, UIDAI](https://uidai.gov.in/en/enrolment-and-update), Time for enrolment (supports duration; read 2026-12-29)
   > For child age-group (0-18 yrs) Normally up to 30 days from the date of enrolment.
3. [Citizen's Charter 2026, UIDAI](https://backend.uidai.gov.in/get/files/media/document/2026-11/UIDAI-Citizens-Charter-2026.pdf), 6.2, item 1 (table) (supports duration; read 2026-12-29)
   > For age-group (0-18 yrs), normally up to 30 days from the date of enrolment
4. [Citizen's Charter 2026, UIDAI](https://backend.uidai.gov.in/get/files/media/document/2026-11/UIDAI-Citizens-Charter-2026.pdf), 6.3, item 1 (table) (supports duration; read 2026-12-29)
   > Normally, within 30 days of Aadhaar Number generation/ update (except mobile & email update), Aadhaar letter is delivered through first class franking mode (untrackable) services of India Post at the address registered with UIDAI.
5. [Aadhaar Enrolment, UIDAI](https://uidai.gov.in/en/aadhaar-enrolment) (supports fee; read 2026-12-29)
   > Aadhaar enrolment is free of cost.

**Recommendation: B.** The total time is our own sum, and the enrolment page still shows 180 days without naming an age.

Your decision: ____________ Name: ____________ Date: ____________

<a id="digilocker_verified_account"></a>

### Open a DigiLocker account and verify it with Aadhaar

| `digilocker_verified_account` | |
|---|---|
| Gives | DigiLocker account verified with Aadhaar |
| Authority | Ministry of Electronics and Information Technology |
| Office | DigiLocker (online). How: online at <https://www.digilocker.gov.in/> |
| Area | All of India |
| Who it is for | Everyone |
| Must have | Receive the one-time password: Mobile number that receives Aadhaar OTPs |
| One of each | Aadhaar number: You know your Aadhaar number / e-Aadhaar (download) / Aadhaar card / Copy of Aadhaar card (any 1) |
| Fee | free (stated by the source) |
| Time | 1 day (our estimate). Sign-up is online, with a one-time password and a PIN. No waiting time is stated. |
| Visits | 0 (our estimate). Everything happens online. |
| Sources disagree | No |
| Still uncertain | DigiLocker states no waiting time. The one day is our estimate. Please accept it, or try the sign-up once.<br>Does an account verified with another Government ID also give access to issued documents? The FAQ does not name the IDs. |
| Limits | The page also mentions "another supported Government ID" and a face scan. These ways are not modelled.<br>A masked Aadhaar is not enough. You need all 12 digits. |
| Unverified rules that give what is needed, if the person does not have it | Aadhaar number: `aadhaar_retrieve_number` (B), `aadhaar_retrieve_by_phone` (B), `aadhaar_download` (A), `aadhaar_order_pvc_card` (A), `aadhaar_enrol_adult` (B), `aadhaar_enrol_child_under_5` (B), `aadhaar_enrol_child_5_to_17` (B)<br>Receive the one-time password: `aadhaar_update_mobile` (B) |

Sources:

1. [Frequently Asked Questions, DigiLocker](https://www.digilocker.gov.in/web/about/faq) (supports result, requires, fee, procedure; read 2026-12-29)
   > verifying your account using Aadhaar or another supported Government ID unlocks additional features such as: [...] Fetch issued documents [...] Yes, DigiLocker is completely free for citizens of India [...] For linking your DigiLocker account with Aadhaar, your mobile must be linked with your Aadhaar number.

**Recommendation: B.** Requirements and fee are official. The time is our own estimate, and a second way to verify is not modelled.

Your decision: ____________ Name: ____________ Date: ____________

## C: Cannot be approved now (2)

Too much is unconfirmed. These rules are drafts.

<a id="driving_licence_duplicate_delhi"></a>

### Get a duplicate Delhi driving licence (private vehicles)

| `driving_licence_duplicate_delhi` | |
|---|---|
| Gives | Driving licence |
| Authority | Transport Department, Government of NCT of Delhi |
| Office | Delhi Transport Department, zonal office that issued the licence. How: in person |
| Area | Delhi (NCT) |
| Who it is for | Was the driving licence issued in Delhi?: yes<br>Does the licence cover transport (commercial) vehicles?: no |
| Must have | No single item |
| One of each | FIR or NCR about the loss: FIR / NCR from a police station (any 1)<br>The licence number, which the police report must mention: You know your driving licence number / Copy of driving licence (any 1)<br>Proof of address: Aadhaar card / e-Aadhaar (download) / Copy of Aadhaar card / Voter ID card / Copy of voter ID card / Passport / Copy of passport / Recent electricity bill / Recent water bill / Bank passbook / Birth certificate / School board certificate / PAN card / Copy of PAN card / Another address proof accepted by the licensing office (any 1) |
| Fee | Rs 400 (stated by the source). Rs 200 for the duplicate and Rs 200 for the smart card. |
| Time | 3 days (our estimate). From the department's charter of July 2015. No current page states a time, so this is not a promise. |
| Visits | 1 (our estimate). The FAQ says that you have to approach the issuing office. An online way may exist. No page counts visits. |
| Sources disagree | Address proof. The department's current page and FAQ ask for it. Its 2012 guidelines waive it when nothing changes, its 2015 charter does not list it, and the national Form 2 asks for it only for new licences and changes of address. The rule follows the current page.<br>The page adds a Rs 200 smart card fee. The FAQ mentions only Rs 200. The rule follows the page.<br>The Delhi page names Form LLD, the national Parivahan page Form 2. The rule follows the Delhi page.<br>The FAQ says that you must approach the office. The department's service list links to an online application, and a national notification of 16 September 2022 allows duplicates online after Aadhaar authentication. |
| Still uncertain | Does the office accept the Delhi Police online Lost Report as the "FIR/NCR"? Delhi Police says that it can be used for a duplicate document, but no Transport Department page mentions it.<br>Which report does the office want when the licence was destroyed by fire or flood, or lost at home?<br>Is proof of address still needed when the address has not changed, and which documents count today?<br>How many days does a duplicate take now? The only figure, three days, is from 2015 or earlier.<br>Can the whole application be made online in Delhi, or is a visit needed for documents, a photo or collection?<br>How does the office check for unpaid challans, and does a private licence holder have to show anything? |
| Limits | An overdue traffic challan stops every licence application until it is settled (Central Motor Vehicles Rules, rule 167, January 2026). This applies to private licences too.<br>A licence that is lost and expired for more than six months needs permission from the department's headquarters.<br>More address proofs are accepted than are listed here. |
| Unverified rules that give what is needed, if the person does not have it | FIR or NCR about the loss: `police_theft_fir_online` (draft)<br>Proof of address: `aadhaar_download` (A), `aadhaar_order_pvc_card` (A), `aadhaar_enrol_adult` (B), `aadhaar_enrol_child_under_5` (B), `aadhaar_enrol_child_5_to_17` (B), `bank_passbook_duplicate_sbi` (draft), `birth_certificate_download_mcd` (draft), `birth_certificate_copy_mcd` (draft), `birth_certificate_digitise_mcd` (draft), `birth_certificate_copy_ndmc` (draft), `birth_register_late_mcd` (draft), `birth_register_late_ndmc` (draft), `pan_reprint_protean` (draft), `pan_reprint_utiitsl` (draft), `pan_new_card_same_number` (draft), `school_certificate_duplicate_cbse_online` (draft), `school_certificate_duplicate_cbse` (draft), `voter_id_replacement` (draft) |

Sources:

1. [Duplicate Driving Licence, Delhi Transport Department](https://transport.delhi.gov.in/transport/duplicate-driving-licence) (supports result, eligibility, requires, fee; read 2026-12-29)
   > Application in Form LLD. FIR/NCR the lost driving licence no. mentioned. Challan clearance report from Delhi Traffic Police (for transport vehicles) Form No 1. [...] Self-Attested copy of valid address Proof Prescribed fee. [...] Issue of Duplicate DL [...] 200+200 (Smart Card) [...] 400
2. [Central Motor Vehicles (Third Amendment) Rules 2026, G.S.R. 48(E)](https://transport.delhi.gov.in/sites/default/files/Transport/circulars-orders/morth_notification.pdf), Rule 167, sub-rule (12), pages 5 and 6 (scanned) (supports requires, eligibility; published 2026-01-20; read 2026-12-29)
   > If no action is taken by the person to whom the challan is issued under sub-rule (7) and (10), in such cases, till the disposal of such challans, applications with respect to the license of offender or registration of motor vehicle, as the case may be, mentioned in the challan shall not be processed by the licensing authority
3. [Citizen's Charter (updated as on July 2015), Delhi Transport Department](https://transport.delhi.gov.in/sites/default/files/2022-08/citizen_charter_2018_transport.pdf), Service 21, and service 11 in the e-SLA list (supports duration, requires, fee; read 2026-12-29)
   > Issuance of second copy of Driving License 3 [...] Intimation of loss and application for duplicate, Form - L.L.D [...] FIR / NCR [...] In case of Loss & mutilated D/L , no challan pending , certificate not required. [...] 03 days [...] Prescribed fee [...] Rs. 400/- including cost of Smart Card
4. [Guidelines for Issuance of Driving Licence, Delhi Transport Department](https://transport.delhi.gov.in/sites/default/files/transport_data/Final+Guidelines+for+Driving+License.pdf), Part A (accepted address proofs) and part E (duplicate licence) (supports requires; published 2012-10-16; read 2026-12-29)
   > Attested copy of above document(s) can be accepted [...] copy of FIR/Police report would be required in all cases of reported loss of any category of Driving Licenses with application for issuance of duplicate driving licenses reported to have been lost.
5. [Form 2 of the Central Motor Vehicles Rules](https://parivahan.gov.in/sites/default/files/DownloadForm/cmvr/FORM-2.pdf) (supports requires; read 2026-12-29)
   > proof to be enclosed, in case of New Learner's Licence or New Driving Licence or Change of Address
6. [Frequently Asked Questions, Delhi Transport Department](https://transport.delhi.gov.in/transport/frequently-asked-questions), What is the procedure to get a duplicate licence (supports procedure, visits; read 2026-12-29)
   > For duplicate license you have to approach the issuing authority and the particulars will be verified from their records.
7. [Notification S.O. 4353(E), online transport services with Aadhaar authentication](https://transport.delhi.gov.in/sites/default/files/Transport/generic_multiple_files/notification_dated_06.09.2022.pdf), Paragraph 1, and service 7 (supports procedure; published 2022-09-16; read 2026-12-29)
   > Any individual desirous of availing various services mentioned in para (2), online through the portal [...] is required to undergo Aadhaar authentication (on voluntary basis) [...] Issue of Duplicate Driving License (DL)

**Recommendation: C.** The accepted police report, proof of address, time and visits are all unconfirmed, and no verified rule produces an FIR or NCR. Only the Transport Department can settle this.

Your decision: ____________ Name: ____________ Date: ____________

<a id="driving_licence_duplicate_delhi_transport"></a>

### Get a duplicate Delhi driving licence (transport vehicles)

| `driving_licence_duplicate_delhi_transport` | |
|---|---|
| Gives | Driving licence |
| Authority | Transport Department, Government of NCT of Delhi |
| Office | Delhi Transport Department, zonal office that issued the licence. How: in person |
| Area | Delhi (NCT) |
| Who it is for | Was the driving licence issued in Delhi?: yes<br>Does the licence cover transport (commercial) vehicles?: yes |
| Must have | Challan clearance report from Delhi Traffic Police: Challan clearance report |
| One of each | FIR or NCR about the loss: FIR / NCR from a police station (any 1)<br>The licence number, which the police report must mention: You know your driving licence number / Copy of driving licence (any 1)<br>Proof of address: Aadhaar card / e-Aadhaar (download) / Copy of Aadhaar card / Voter ID card / Copy of voter ID card / Passport / Copy of passport / Recent electricity bill / Recent water bill / Bank passbook / Birth certificate / School board certificate / PAN card / Copy of PAN card / Another address proof accepted by the licensing office (any 1) |
| Fee | Rs 400 (stated by the source). Rs 200 for the duplicate and Rs 200 for the smart card. |
| Time | 3 days (our estimate). From the department's charter of July 2015. No current page states a time, so this is not a promise. |
| Visits | 1 (our estimate). The FAQ says that you have to approach the issuing office. An online way may exist. No page counts visits. |
| Sources disagree | Address proof. The department's current page and FAQ ask for it. Its 2012 guidelines waive it when nothing changes, its 2015 charter does not list it, and the national Form 2 asks for it only for new licences and changes of address. The rule follows the current page.<br>The page adds a Rs 200 smart card fee. The FAQ mentions only Rs 200. The rule follows the page.<br>The Delhi page names Form LLD, the national Parivahan page Form 2. The rule follows the Delhi page.<br>The FAQ says that you must approach the office. The department's service list links to an online application, and a national notification of 16 September 2022 allows duplicates online after Aadhaar authentication. |
| Still uncertain | How is the challan clearance report obtained, what does it cost, and how long does it take?<br>The questions about private licences apply here too. |
| Limits | An overdue traffic challan stops every licence application until it is settled (Central Motor Vehicles Rules, rule 167, January 2026). This applies to private licences too.<br>A licence that is lost and expired for more than six months needs permission from the department's headquarters.<br>More address proofs are accepted than are listed here. |
| Unverified rules that give what is needed, if the person does not have it | FIR or NCR about the loss: `police_theft_fir_online` (draft)<br>Proof of address: `aadhaar_download` (A), `aadhaar_order_pvc_card` (A), `aadhaar_enrol_adult` (B), `aadhaar_enrol_child_under_5` (B), `aadhaar_enrol_child_5_to_17` (B), `bank_passbook_duplicate_sbi` (draft), `birth_certificate_download_mcd` (draft), `birth_certificate_copy_mcd` (draft), `birth_certificate_digitise_mcd` (draft), `birth_certificate_copy_ndmc` (draft), `birth_register_late_mcd` (draft), `birth_register_late_ndmc` (draft), `pan_reprint_protean` (draft), `pan_reprint_utiitsl` (draft), `pan_new_card_same_number` (draft), `school_certificate_duplicate_cbse_online` (draft), `school_certificate_duplicate_cbse` (draft), `voter_id_replacement` (draft) |

Sources:

1. [Duplicate Driving Licence, Delhi Transport Department](https://transport.delhi.gov.in/transport/duplicate-driving-licence) (supports result, eligibility, requires, fee; read 2026-12-29)
   > Application in Form LLD. FIR/NCR the lost driving licence no. mentioned. Challan clearance report from Delhi Traffic Police (for transport vehicles) Form No 1. [...] Self-Attested copy of valid address Proof Prescribed fee. [...] Issue of Duplicate DL [...] 200+200 (Smart Card) [...] 400
2. [Central Motor Vehicles (Third Amendment) Rules 2026, G.S.R. 48(E)](https://transport.delhi.gov.in/sites/default/files/Transport/circulars-orders/morth_notification.pdf), Rule 167, sub-rule (12), pages 5 and 6 (scanned) (supports requires, eligibility; published 2026-01-20; read 2026-12-29)
   > If no action is taken by the person to whom the challan is issued under sub-rule (7) and (10), in such cases, till the disposal of such challans, applications with respect to the license of offender or registration of motor vehicle, as the case may be, mentioned in the challan shall not be processed by the licensing authority
3. [Citizen's Charter (updated as on July 2015), Delhi Transport Department](https://transport.delhi.gov.in/sites/default/files/2022-08/citizen_charter_2018_transport.pdf), Service 21, and service 11 in the e-SLA list (supports duration, requires, fee; read 2026-12-29)
   > Issuance of second copy of Driving License 3 [...] Intimation of loss and application for duplicate, Form - L.L.D [...] FIR / NCR [...] In case of Loss & mutilated D/L , no challan pending , certificate not required. [...] 03 days [...] Prescribed fee [...] Rs. 400/- including cost of Smart Card
4. [Guidelines for Issuance of Driving Licence, Delhi Transport Department](https://transport.delhi.gov.in/sites/default/files/transport_data/Final+Guidelines+for+Driving+License.pdf), Part A (accepted address proofs) and part E (duplicate licence) (supports requires; published 2012-10-16; read 2026-12-29)
   > Attested copy of above document(s) can be accepted [...] copy of FIR/Police report would be required in all cases of reported loss of any category of Driving Licenses with application for issuance of duplicate driving licenses reported to have been lost.
5. [Form 2 of the Central Motor Vehicles Rules](https://parivahan.gov.in/sites/default/files/DownloadForm/cmvr/FORM-2.pdf) (supports requires; read 2026-12-29)
   > proof to be enclosed, in case of New Learner's Licence or New Driving Licence or Change of Address
6. [Frequently Asked Questions, Delhi Transport Department](https://transport.delhi.gov.in/transport/frequently-asked-questions), What is the procedure to get a duplicate licence (supports procedure, visits; read 2026-12-29)
   > For duplicate license you have to approach the issuing authority and the particulars will be verified from their records.
7. [Notification S.O. 4353(E), online transport services with Aadhaar authentication](https://transport.delhi.gov.in/sites/default/files/Transport/generic_multiple_files/notification_dated_06.09.2022.pdf), Paragraph 1, and service 7 (supports procedure; published 2022-09-16; read 2026-12-29)
   > Any individual desirous of availing various services mentioned in para (2), online through the portal [...] is required to undergo Aadhaar authentication (on voluntary basis) [...] Issue of Duplicate Driving License (DL)

**Recommendation: C.** The accepted police report, proof of address, time and visits are all unconfirmed, and no verified rule produces an FIR or NCR. Only the Transport Department can settle this.

Your decision: ____________ Name: ____________ Date: ____________
