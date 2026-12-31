# Rules that are not proposed for approval

Generated from the rule files by `python -m app.rules.packet`. Do not edit it by hand.

**Nobody has verified a rule listed here.** The pages were read and quoted by an AI assistant. A rule enters a plan only after a person has compared it with its sources.

The proposed rules are in the [verification packet](VERIFICATION_PACKET.md).

## Not ready (23)

Something is unknown. Each rule names it. An answer from the office is enough, if you note who gave it and when.

### Bank passbook

<a id="bank_passbook_duplicate_sbi"></a>

#### Get a duplicate SBI passbook

Rule `bank_passbook_duplicate_sbi`, national. Office: Your State Bank of India branch

- [ ] **How to apply:** in person
- [ ] **Who it is for:** Is the account with State Bank of India?: yes
- [ ] **Documents needed:** none
- [ ] **Fee:** Rs 100 (stated by the source). GST is added to the Rs 100 charge and is not counted here.
- [ ] **Time:** **unknown**
- [ ] **Visits:** 1 (our estimate). One visit to the branch. The rules do not count visits.
- [ ] **Limitation:** Only for State Bank of India. Other banks set their own rules.
- [ ] **Open question:** The rules mention "necessary enquiries" and "formalities" without listing them. Which identity proof does the branch ask for?
- [ ] **Open question:** The page does not state a time.
- [ ] **Open question:** Is the charge from September 2024 still current?

Sources:

1. [Savings Bank Rules (abridged), State Bank of India](https://sbi.bank.in/web/personal-banking/accounts/saving-account/savings-bank-rulesabridged), Rule 20 (supports result, eligibility, requires, procedure; read 2026-12-29)
   > Duplicate in lieu of the lost or mutilated pass book may be issued on receipt of a written request from the account holder after necessary enquiries, completion of formalities and recovery of prescribed charges.
2. [Service charges, State Bank of India](https://sbi.bank.in/documents/16012/76239/Annexure+30.09.2024.pdf/9b8f03ee-8845-de32-906b-df3dd5bb58e9?t=1731073566326) (supports fee; published 2024-09-30; read 2026-12-29)
   > 100/- + GST for issue of duplicate passbook.

### Birth certificate

<a id="birth_certificate_download_mcd"></a>

#### Download a registered birth certificate from the MCD portal

Rule `birth_certificate_download_mcd`, delhi. Office: Municipal Corporation of Delhi, Registration of Birth and Death (online)

- [ ] **How to apply:** online at <https://mcdonline.nic.in/>
- [ ] **Who it is for:** Was the birth registered?: yes
- [ ] **Who it is for:** Was the birth in the New Delhi Municipal Council area?: no
- [ ] **Mobile number for signing in:** Any mobile number that can receive messages
- [ ] **Email address for signing up:** An email address that you can open
- [ ] **Fee:** **unknown**. This does not mean free.
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). The manual calls the process online and faceless.
- [ ] **Limitation:** MCD says that records from before 2008 are not digitised. For these, use the Central Record Room.
- [ ] **Limitation:** Births in the Delhi Cantonment are handled by the Cantonment Board.
- [ ] **Point to check:** The downloaded certificate is modelled as the certificate itself, because it is what MCD issues now.
- [ ] **Open question:** The manual lists fees for late registration and for adding a name, but says nothing about downloading an old certificate.
- [ ] **Open question:** It does not say whether the download is immediate.

Sources:

1. [RBD Portal, Citizen Informant User Manual, version 2.0, MCD](https://mcdonline.nic.in/rbd/web/citizen/hospital/downloadRBDdocuments/rbdusercitmanual), Sections 3.2.1 and 3.3.1 (supports result, eligibility, requires, procedure; read 2026-12-29)
   > Mobile Number (this becomes your login ID) Email Address [...] By Personal Details Date of Birth, Gender, Mother's Name, Father's Name (all mandatory) [...] View & Download Certificate
2. [Standard Operating Procedure, Registration of Birth and Death, MCD](https://mcdonline.nic.in/rbd/web/citizen/hospital/downloadRBDdocuments/rbdsop), Legacy data (supports eligibility; read 2026-12-29)
   > The Legacy data (old data) will be available as per digitization. (Data prior to 2008 has not been digitized).

<a id="birth_certificate_copy_mcd"></a>

#### Ask MCD's Central Record Room for a birth certificate that is not online

Rule `birth_certificate_copy_mcd`, delhi. Office: Municipal Corporation of Delhi, Central Record Room

- [ ] **How to apply:** in person
- [ ] **Who it is for:** Was the birth registered?: yes
- [ ] **Who it is for:** Was the birth in the New Delhi Municipal Council area?: no
- [ ] **Documents needed:** none
- [ ] **Fee:** **unknown**. This does not mean free.
- [ ] **Time:** 7 days (stated by the source)
- [ ] **Visits:** 1 (our estimate). The manual says to visit or contact the record room.
- [ ] **Limitation:** Births in the Delhi Cantonment are handled by the Cantonment Board.
- [ ] **Open question:** The manual says to bring "your original documents" without naming them. What if they were lost too?
- [ ] **Open question:** The Revenue Department page gives an old fee (Rs 5 per copy plus search charges). What does MCD charge now?

Sources:

1. [RBD Portal, Citizen Informant User Manual, version 2.0, MCD](https://mcdonline.nic.in/rbd/web/citizen/hospital/downloadRBDdocuments/rbdusercitmanual), Section 3.3.1, Record not found (supports result, eligibility, procedure; read 2026-12-29)
   > If your record is not found in the system, please visit or contact the Central Record Room (CRR) of MCD with your original documents for assistance.
2. [Issue of Orders for Delayed Registration of Birth/Death, Delhi Revenue Department](https://revenue.delhi.gov.in/revenue/issue-orders-delayed-registration-birthdeath) (supports result, duration; read 2026-12-29)
   > The Birth and Death Certificates in Delhi are issued by the Local Bodies namely MCD, NDMC, Delhi Cantonment Board within 7 days from the date of receipt of application from the applicant provided the birth /death has already been registered.

<a id="birth_certificate_digitise_mcd"></a>

#### Turn a copy of an old paper birth certificate into a digital one

Rule `birth_certificate_digitise_mcd`, delhi. Office: Municipal Corporation of Delhi, Registration of Birth and Death (online)

- [ ] **How to apply:** online at <https://mcdonline.nic.in/>
- [ ] **Who it is for:** Was the birth registered?: yes
- [ ] **Who it is for:** Was the birth in the New Delhi Municipal Council area?: no
- [ ] **Scan of the old certificate:** Copy of birth certificate
- [ ] **Mobile number for signing in:** Any mobile number that can receive messages
- [ ] **Email address for signing up:** An email address that you can open
- [ ] **Fee:** **unknown**. This does not mean free.
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). The manual calls the process online and faceless.
- [ ] **Limitation:** Only for certificates issued before 10 June 2004.
- [ ] **Open question:** Which "other required documents" are needed?
- [ ] **Open question:** Is a scan of a photocopy accepted when the original is lost?
- [ ] **Open question:** The manual states no fee and no time for this.

Sources:

1. [RBD Portal, Citizen Informant User Manual, version 2.0, MCD](https://mcdonline.nic.in/rbd/web/citizen/hospital/downloadRBDdocuments/rbdusercitmanual), Section 4, Digitize Old / Manual Certificates (supports result, eligibility, requires, procedure; read 2026-12-29)
   > This feature is only for certificates ISSUED BEFORE 10 June 2004 that exist only in manual/paper form. [...] Upload a scanned copy of the original certificate and other required documents. [...] Upon approval by MCD officials, the digital certificate will be available for download

<a id="birth_certificate_copy_ndmc"></a>

#### Get a copy of a registered birth certificate from NDMC

Rule `birth_certificate_copy_ndmc`, delhi. Office: New Delhi Municipal Council, Birth and Death Registration

- [ ] **How to apply:** in person
- [ ] **Who it is for:** Was the birth registered?: yes
- [ ] **Who it is for:** Was the birth in the New Delhi Municipal Council area?: yes
- [ ] **Documents needed:** none
- [ ] **Fee:** Rs 27 (stated by the source). Rs 20 for one copy and Rs 7 to search an old record.
- [ ] **Time:** 11 days (our estimate). NDMC states 4 to 7 working days. Eleven calendar days allow for two weekends.
- [ ] **Visits:** 1 (our estimate). One visit to submit the application. NDMC does not count visits.
- [ ] **Sources disagree:** The Delhi Revenue Department names Rs 5 per copy and Rs 2 per search. The rule follows NDMC, which issues the certificate.
- [ ] **Open question:** The page does not say what identity proof the applicant must show.

Sources:

1. [Birth and Death Certificate Registration FAQs, NDMC](https://www.ndmc.gov.in/faq/birth_death_faqs.aspx) (supports result, eligibility, fee, duration, procedure; read 2026-12-29)
   > To get Birth or Death Certificate, one can submit the prescribed application [...] For Birth Certificate, Rs. 20/- will be charged for one copy as a fee. [...] To Search any old record, Rs. 7/- will be charged as a fee.

<a id="birth_register_late_mcd"></a>

#### Register a birth with MCD after one year

Rule `birth_register_late_mcd`, delhi. Office: Municipal Corporation of Delhi, Registrar of Births and Deaths (online)

- [ ] **How to apply:** online at <https://mcdonline.nic.in/>
- [ ] **Who it is for:** Was the birth registered?: no
- [ ] **Who it is for:** Was the birth in the New Delhi Municipal Council area?: no
- [ ] **Who it is for:** Age in completed years: 1 or more
- [ ] **SDM order:** SDM order for late birth registration
- [ ] **Identity of father and mother:** Identity proof of father and mother
- [ ] **Mobile number for signing in:** Any mobile number that can receive messages
- [ ] **Email address for signing up:** An email address that you can open
- [ ] **Fee:** Rs 10 (stated by the source)
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). The manual calls the process online and faceless.
- [ ] **Limitation:** MCD accepts several documents as identity proof, including a ration card, voter ID, Aadhaar, passport and bank passbook.
- [ ] **Limitation:** The informant's own identity proof is also needed.
- [ ] **Open question:** No page states how long registration takes.

Sources:

1. [Registration of Birth and Death, MCD](https://rbd.mcdonline.nic.in/rbd/web/citizen/info), Time of registration (supports result, eligibility, requires; read 2026-12-29)
   > UID of Informant and Father & Mother, SDM order Copy
2. [RBD Portal, Citizen Informant User Manual, version 2.0, MCD](https://mcdonline.nic.in/rbd/web/citizen/hospital/downloadRBDdocuments/rbdusercitmanual), Sections 3.2.1 and 7.1 (supports requires, fee, procedure; read 2026-12-29)
   > Mobile Number (this becomes your login ID) Email Address [...] After 1 year (365 days+) Rs. 10/-

<a id="birth_register_late_ndmc"></a>

#### Register a birth with NDMC after one year

Rule `birth_register_late_ndmc`, delhi. Office: New Delhi Municipal Council, Registrar of Births and Deaths

- [ ] **How to apply:** in person
- [ ] **Who it is for:** Was the birth registered?: no
- [ ] **Who it is for:** Was the birth in the New Delhi Municipal Council area?: yes
- [ ] **Who it is for:** Age in completed years: 1 or more
- [ ] **SDM order:** SDM order for late birth registration
- [ ] **Fee:** Rs 15 (stated by the source)
- [ ] **Time:** **unknown**
- [ ] **Visits:** 1 (our estimate). One visit to submit the order. NDMC does not count visits.
- [ ] **Open question:** Does NDMC ask for the parents' identity proof as well, as MCD does?
- [ ] **Open question:** The page does not state how long late registration takes.

Sources:

1. [Birth and Death Certificate Registration FAQs, NDMC](https://www.ndmc.gov.in/faq/birth_death_faqs.aspx) (supports result, eligibility, requires, fee; read 2026-12-29)
   > After 1 year of the occurrence of Birth/Death - SDM Order from local area + Rs. 15/- will be charged as a late fee.

### SDM order for late birth registration

<a id="birth_sdm_order"></a>

#### Get an SDM order to register a birth after one year

Rule `birth_sdm_order`, delhi. Office: Sub-Divisional Magistrate for the place of birth

- [ ] **How to apply:** in person
- [ ] **Who it is for:** Was the birth registered?: no
- [ ] **Who it is for:** Age in completed years: 1 or more
- [ ] **Proof of birth:** 1 of: Proof of birth / School board certificate
- [ ] **Affidavit with place, date and time of birth:** Affidavit about the birth
- [ ] **Copy of ration card:** 1 of: Ration card (printed) / Copy of ration card
- [ ] **Fee:** **unknown**. This does not mean free.
- [ ] **Time:** 30 days (stated by the source). The longer of two official limits. See the conflict.
- [ ] **Visits:** 1 (our estimate). One visit to submit the papers. The page does not count visits.
- [ ] **Limitation:** The police verify the claim, except when the order is based on a school leaving certificate.
- [ ] **Sources disagree:** The Revenue Department says normally within 21 days, Delhi's list of service time limits says 30. The rule counts 30.
- [ ] **Open question:** Does a school certificate replace other proof of birth, or is it additional?
- [ ] **Open question:** Is a downloaded e-Ration card accepted as the copy? What if the family has no ration card?
- [ ] **Open question:** The page does not state a fee.

Sources:

1. [Issue of Orders for Delayed Registration of Birth/Death, Delhi Revenue Department](https://revenue.delhi.gov.in/revenue/issue-orders-delayed-registration-birthdeath), Which papers do I take with me (supports result, eligibility, requires, duration; read 2026-12-29)
   > Proof of Birth/Death of the person in respect of whom certificate is required. [...] Affidavit specifying place, date and time of birth/death of the person. [...] Copy of Ration Card. [...] You should be getting a response normally within 21 days.
2. [Consolidated List of Services covered under e-SLA, Government of NCT of Delhi](https://delhi.gov.in/sites/default/files/documents/EslaNotification%281%29_1.pdf), Issuance of delayed birth order (supports duration; read 2026-12-29)
   > Issuance Of Delayed Birth Order Thirty days

### Disaster relief payment

<a id="disaster_relief_house_damage_delhi"></a>

#### Claim relief for a home damaged by fire or a natural calamity

Rule `disaster_relief_house_damage_delhi`, delhi. Office: Deputy Commissioner (Revenue) of your district

- [ ] **How to apply:** in person
- [ ] **Who it is for:** Was your home damaged by fire or a natural calamity?: yes
- [ ] **Documents needed:** none
- [ ] **Fee:** **unknown**. This does not mean free.
- [ ] **Time:** **unknown**
- [ ] **Visits:** 1 (our estimate). One visit to ask. The source does not count visits.
- [ ] **Limitation:** Relief is decided by the government. It is not guaranteed.
- [ ] **Open question:** The source is a draft plan from 2014-15. Which scheme and amounts apply now? The Revenue Department's relief pages name none for damaged homes.
- [ ] **Open question:** No application form, document list, deadline or processing time was found.

Sources:

1. [Delhi Disaster Management Plan, Volume 2, Annexure I (draft, 2014-15)](https://ddma.delhi.gov.in/sites/default/files/ddma/universal/delhi_draft_state_plan_09042015_part_iii.pdf), Annexure I (supports result, eligibility; read 2026-12-29)
   > the power to sanction of relief to victims has been delegated to Deputy Commissioners of Revenue in the Districts. [...] Damage to residential unit (in riots/fire/ natural calamities / Other than Jhuggies)

### Driving licence in DigiLocker

<a id="driving_licence_digital"></a>

#### Show your driving licence in DigiLocker

Rule `driving_licence_digital`, national. Office: DigiLocker (online)

- [ ] **How to apply:** online at <https://www.digilocker.gov.in/>
- [ ] **Who it is for:** Was the driving licence issued in Delhi?: yes
- [ ] **Verified DigiLocker account:** DigiLocker account verified with Aadhaar
- [ ] **Find your licence:** 1 of: You know your driving licence number / Copy of driving licence
- [ ] **Fee:** free (stated by the source)
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). Everything happens online.
- [ ] **Limitation:** This is a digital record. It does not replace the card where an office asks for the original.
- [ ] **Open question:** Which details does DigiLocker ask for, and does the Delhi Transport Department provide every licence?
- [ ] **Open question:** DigiLocker warns that a document may be missing if the issuer has not made it available.

Sources:

1. [Frequently Asked Questions, DigiLocker](https://www.digilocker.gov.in/web/about/faq) (supports result, fee; read 2026-12-29)
   > Fetch issued documents (e.g., CBSE, Income Tax Department, State Transport Departments). [...] Is DigiLocker free to use? Yes, DigiLocker is completely free for citizens of India

### PAN card

<a id="pan_reprint_protean"></a>

#### Reprint a PAN card through Protean

Rule `pan_reprint_protean`, national. Office: Protean PAN services (online), for the Income Tax Department

- [ ] **How to apply:** online at <https://onlineservices.proteantech.in/paam/ReprintEPan.html>
- [ ] **Who it is for:** Was the latest PAN application made through Protean (NSDL) or the income tax e-Filing portal?: yes
- [ ] **PAN:** 1 of: You know your PAN / Copy of PAN card / PAN intimation letter
- [ ] **Aadhaar number:** 1 of: You know your Aadhaar number / e-Aadhaar (download) / Aadhaar card / Copy of Aadhaar card
- [ ] **Receive the one-time password:** 1 of: Mobile number in your PAN records / Email address in your PAN records
- [ ] **Fee:** Rs 50 (stated by the source). Rs 959 for an address outside India.
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). The request is online and the card comes by post.
- [ ] **Limitation:** Only when nothing on the card has to change.
- [ ] **Limitation:** Also for a PAN obtained as an Instant e-PAN.
- [ ] **Limitation:** If neither your mobile nor your email is in the PAN records, use the application with documents instead.
- [ ] **Open question:** No official page states how long the reprint or its delivery takes.

Sources:

1. [Request for Reprint of PAN Card, Protean](https://onlineservices.proteantech.in/paam/ReprintEPan.html), Instructions and form (supports result, eligibility, requires, fee; read 2026-12-29)
   > This facility can be availed by those PAN holders whose latest PAN application was processed through Protean [...] For dispatch of PAN card within India(inclusive of taxes) - Rs 50.00 [...] PAN card will be dispatched to the communication address as per the latest details available with Income Tax Department. PAN* Aadhaar(Only for Individual)* Date of Birth*
2. [Guidelines for Reprint of PAN Card, Protean](https://tinpan.proteantech.in/downloads/GUIDELINES_FOR_REPRINT_OF_PAN_CARD_THROUGH_SEPARATE_ONLINE_LINK.pdf), Guideline 3 (supports requires, procedure; read 2026-12-29)
   > Either mobile number or e-mail ID must be present in ITD PAN database for receiving One Time PIN (OTP). Else, the applicant would be required to submit his/her application using PAN Change Request form.

<a id="pan_reprint_utiitsl"></a>

#### Reprint a PAN card through UTIITSL

Rule `pan_reprint_utiitsl`, national. Office: UTIITSL PAN services (online), for the Income Tax Department

- [ ] **How to apply:** online at <https://www.pan.utiitsl.com/PAN_ONLINE/reprintHome>
- [ ] **Who it is for:** Was the PAN issued through UTIITSL or as an Instant e-PAN?: yes
- [ ] **PAN:** 1 of: You know your PAN / Copy of PAN card / PAN intimation letter
- [ ] **Fee:** Rs 50 (stated by the source). Rs 959 for an address outside India.
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). The request is online and the card comes by post.
- [ ] **Limitation:** Only when nothing on the card has to change.
- [ ] **Limitation:** The card goes to the address on record.
- [ ] **Limitation:** The form also has a field for the Aadhaar number. It is not marked as mandatory.
- [ ] **Open question:** No official page states how long the reprint or its delivery takes.
- [ ] **Open question:** Does the form send a one-time password to the mobile or email on record, as Protean's does?

Sources:

1. [Facility for reprint PAN Card, UTIITSL](https://www.pan.utiitsl.com/PAN_ONLINE/reprintHome), Instructions and form (supports result, eligibility, requires, fee; read 2026-12-29)
   > This facility is available for the users where in PAN application processed and PAN card is dispatched through UTIITSL or PAN is obtained using Instant e-PAN facility through Income Tax Department. To avail this facility, the applicants need to apply and pay by making an online fee payment of Rs.50.00 (inclusive of taxes) for delivery to an Indian address

<a id="pan_new_card_same_number"></a>

#### Apply for a new PAN card with documents (Form PAN CR-01)

Rule `pan_new_card_same_number`, national. Office: Protean or UTIITSL PAN services, for the Income Tax Department

- [ ] **How to apply:** post, in person at <https://tinpan.proteantech.in/services/pan/instructionscorr.html>
- [ ] **Who it is for:** Has this person been given a PAN?: yes
- [ ] **Proof of identity:** 1 of: Aadhaar card / e-Aadhaar (download) / Copy of Aadhaar card / Voter ID card / Copy of voter ID card / Driving licence / Copy of driving licence / Passport / Copy of passport / Ration card (printed)
- [ ] **Proof of address:** 1 of: Aadhaar card / e-Aadhaar (download) / Copy of Aadhaar card / Voter ID card / Copy of voter ID card / Driving licence / Copy of driving licence / Passport / Copy of passport / Recent electricity bill / Recent water bill / Recent landline or broadband bill
- [ ] **Proof of date of birth:** 1 of: Aadhaar card / e-Aadhaar (download) / Copy of Aadhaar card / Voter ID card / Copy of voter ID card / Driving licence / Copy of driving licence / Passport / Copy of passport / School board certificate / Birth certificate
- [ ] **Proof of PAN, or an FIR about its loss:** 1 of: Copy of PAN card / e-PAN (digital PAN card) / PAN intimation letter / FIR
- [ ] **Two photographs:** Passport-size photographs
- [ ] **Mobile number for the form:** Any mobile number that can receive messages
- [ ] **Email address for the form:** An email address that you can open
- [ ] **Fee:** Rs 101 to Rs 107 (stated by the source). Rs 107 with papers sent by post or at a centre, Rs 101 for the paperless way. Rs 1,017 for an address outside India.
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). The papers can be sent by post.
- [ ] **Limitation:** This gives a new card with the same PAN. It is not a new PAN.
- [ ] **Limitation:** If you have an Aadhaar number, you must write it on the form.
- [ ] **Limitation:** More documents are accepted than are listed here. A ration card must carry your photograph.
- [ ] **Limitation:** Without proof of PAN or an FIR, Protean may still try, but the fee is lost if the details do not match.
- [ ] **Sources disagree:** The instructions first ask for an FIR after a loss, and then say that an application without proof of PAN or an FIR is processed on a "good effort" basis. The rule asks for one of them.
- [ ] **Open question:** The pages say "FIR". Is the Delhi Police online Lost Report accepted instead? No official page says so.
- [ ] **Open question:** No official page states a processing time.

Sources:

1. [Instructions for Form PAN CR-01, UTIITSL](https://www.pan.utiitsl.com/downloadFile?FileName=PAN%20CR%20Instruction%20-%20Individuals.pdf), Instructions (b), (c) and (e), and item 7 (supports requires, procedure; read 2026-12-29)
   > In case of loss of PAN card, a copy of FIR to [...] Aadhaar number is mandatory except for exempt category. Every Person who possesses Aadhaar shall mandatorily quote Aadhaar in the application. [...] should affix two recent colour photographs [...] It is mandatory for the applicants to mention their "Mobile Number" and "e-mail id".
2. [Instructions for PAN Correction, Protean](https://tinpan.proteantech.in/services/pan/instructionscorr.html) (supports result, eligibility, requires; read 2026-12-29)
   > In case of loss of PAN card, a copy of FIR to be submitted along with this form. [...] If proof of PAN (as stated above) is not submitted, the application will be processed on a 'good effort' basis even without a copy of FIR.
3. [Reprint of PAN Card, Change or Correction in PAN Data, Protean](https://tinpan.proteantech.in/faqs/pan/faq-pan-reqfornewpan.html), Fee table (supports fee; read 2026-12-29)
   > Dispatch of physical PAN Card in India (Communication address is Indian address)

### e-PAN (digital PAN card)

<a id="pan_download_utiitsl"></a>

#### Get the e-PAN by email from UTIITSL

Rule `pan_download_utiitsl`, national. Office: UTIITSL PAN services (online), for the Income Tax Department

- [ ] **How to apply:** online at <https://www.pan.utiitsl.com/PAN_ONLINE/ePANCardHome>
- [ ] **Who it is for:** Was the PAN issued through UTIITSL or as an Instant e-PAN?: yes
- [ ] **PAN:** 1 of: You know your PAN / Copy of PAN card / PAN intimation letter
- [ ] **Receive the one-time password and the e-PAN:** Email address in your PAN records
- [ ] **Fee:** Rs 0 to Rs 8.26 (stated by the source). Free within one month of the last issue of the e-PAN, Rs 8.26 after that.
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). The request is online and the e-PAN comes by email.
- [ ] **Limitation:** Only for a PAN applied for or corrected through UTIITSL.
- [ ] **Limitation:** If your email is not in the PAN records, it must be added with a correction request first.
- [ ] **Open question:** The page does not say how soon the e-PAN arrives.

Sources:

1. [Facility for download of e-PAN Card, UTIITSL](https://www.pan.utiitsl.com/PAN_ONLINE/ePANCardHome), Notes under the form (supports result, eligibility, requires, fee; read 2026-12-29)
   > The ePAN will be send only on the eMail ID available as per PAN records with Income Tax Department. [...] For requests received after one month of last issuance of their e-PAN, the Applicant shall have to make an online payment of Rs.8.26 (inclusive of taxes) against every request of their e-PAN. [...] The request for e-PAN will be verified with OTP based authentication through email only.
2. [General questions about PAN, Protean](https://tinpan.proteantech.in/faqs/pan/faq-pan-general.html) (supports result; read 2026-12-29)
   > e-PAN is a digitally signed PAN card issued in electronic form and it is a valid proof of allotment of PAN.

### Delhi Police online Lost Report

<a id="police_lost_report_online"></a>

#### File a Lost Report online with Delhi Police

Rule `police_lost_report_online`, delhi. Office: Delhi Police (online)

- [ ] **How to apply:** online at <https://lostfound.delhipolice.gov.in/>
- [ ] **Who it is for:** Were the documents lost or stolen in Delhi?: yes
- [ ] **Who it is for:** Were the documents stolen?: no
- [ ] **Email address, where the signed report is sent:** An email address that you can open
- [ ] **Mobile number, which the form asks for:** 1 of: Any mobile number that can receive messages / Mobile number that receives Aadhaar OTPs
- [ ] **Fee:** **unknown**. This does not mean free.
- [ ] **Time:** immediate (stated by the source). A plan counts it as the same day.
- [ ] **Visits:** 0 (our estimate). The FAQ says that the report can be lodged from anywhere and need not be taken to a station.
- [ ] **Limitation:** Only for items lost in Delhi.
- [ ] **Limitation:** Not for theft or any other crime. In that case report the crime instead.
- [ ] **Limitation:** The police only keep a record. They do not investigate.
- [ ] **Sources disagree:** The FAQ says that the mobile number is optional. The form marks it as required. The rule follows the form.
- [ ] **Point to check:** The form asks for the place of loss in Delhi and has room for a house or flat, so a loss at home seems possible. No page confirms it.
- [ ] **Point to check:** Delhi Police says that no office visit or police enquiry follows. An office that issues a duplicate may still ask for proof of identity.
- [ ] **Open question:** Is it free? The FAQ, the form and Standing Order 430 name no fee, but none of them says that it is free. The last step was not tried, because that would file a report.
- [ ] **Open question:** Is it meant for documents destroyed by fire or flood? Every page speaks only of lost articles and documents.
- [ ] **Open question:** Which offices accept it instead of an FIR or an NCR? Delhi Police can only speak for its own report.

Sources:

1. [Delhi Police Lost Report, Frequently Asked Questions](https://lostfound.delhipolice.gov.in/LostApp/faq.pdf), Questions 3, 5, 6, 11 and 12 (supports result, eligibility, requires, duration, procedure; read 2026-12-29)
   > A digitally signed `LOST REPORT' will be instantaneously sent back on the complainant's mobile phone and e-mail address. [...] This service can be used to lodge a `LOST REPORT' for any article/document lost in Delhi. [...] Missing/lost articles are related to any crime. [...] Except the fields of day (DD), time (HH- MM) and mobile number all other fields are mandatory. [...] Yes, it is digitally signed and can be verified online by the authority which has to reissue a lost document.
2. [Standing Order 430/2014, police report for articles and documents lost in Delhi](https://delhipolice.gov.in/doc/standing-order/430.pdf) (supports result, eligibility, procedure; read 2026-12-29)
   > The report so generated can be used for record or re-issue of duplicate lost document/article after obtaining identity proof for any authority. No enquiry or investigation is required to be conducted on the information received about the lost articles. This facility is not available for any loss due to theft or any crime and complainant shall contact police station in such cases.
3. [Police Report of Article/Document Lost in Delhi, the form](https://lostfound.delhipolice.gov.in/LostApp/Index.aspx) (supports eligibility, requires; read 2026-12-29)
   > This application is for lodging report of Article/Document lost in Delhi.

### FIR

<a id="police_theft_fir_online"></a>

#### Report stolen documents online (theft e-FIR)

Rule `police_theft_fir_online`, delhi. Office: Delhi Police (online)

- [ ] **How to apply:** online at <https://propertytheft.delhipolice.gov.in/>
- [ ] **Who it is for:** Were the documents lost or stolen in Delhi?: yes
- [ ] **Who it is for:** Were the documents stolen?: yes
- [ ] **Documents needed:** none
- [ ] **Fee:** free (stated by the source)
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). The charter describes an online report.
- [ ] **Limitation:** Only for theft. A lost document needs a Lost Report instead.
- [ ] **Open question:** The form behind the first page could not be opened (too many redirects). What does it ask for, and who may not use it?
- [ ] **Open question:** No page read says how soon the FIR is issued.

Sources:

1. [Citizen's Charter, Delhi Police](https://delhipolice.gov.in/doc/Citizen_Charter.pdf), Cognizable offence, (a) and (b) (supports result, eligibility, fee, procedure; read 2026-12-29)
   > a copy of the FIR will be given to the complainant free of cost [...] If the complaint pertains to the theft of a motor vehicle or property, the complainant will have the option to lodge an e-FIR by logging on to Delhi Police website
2. [Property theft e-FIR, Delhi Police](https://propertytheft.delhipolice.gov.in/) (supports eligibility; read 2026-12-29)
   > Please lodge your report through Lost Report app, if your property has been lost or you do not remember where you had kept it.

### e-Ration card

<a id="ration_card_download"></a>

#### Download the e-Ration card again

Rule `ration_card_download`, delhi. Office: Delhi Food and Supplies Department (online)

- [ ] **How to apply:** online at <https://edistrict.delhigovt.nic.in/>
- [ ] **Who it is for:** Is the family already on a Delhi ration card?: yes
- [ ] **Documents needed:** none
- [ ] **Fee:** **unknown**. This does not mean free.
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). The department describes a download.
- [ ] **Limitation:** The department says a ration card cannot be used as proof of identity or address.
- [ ] **Open question:** What does the portal ask for at sign-in? New users need Aadhaar authentication.
- [ ] **Open question:** The page states no fee and no time. An undated Delhi list gives 12 days for a duplicate card, which may predate the download.

Sources:

1. [Ration Card FAQ, Delhi Food and Supplies Department](https://fsd.delhi.gov.in/fs/ration-card), Questions 17, 26 and 35 (supports result, eligibility, procedure; read 2026-12-29)
   > Department issues e-Ration Card which can be downloaded. [...] This can't be used for any Identity & Address Proof. [...] Applicants can log in to the Delhi e-District Portal, which redirects them to the Smart PDS Portal, where they can click on "Download Ration Card" to download their e-Ration Card.

<a id="ration_card_new"></a>

#### Apply for a new ration card (NFS card)

Rule `ration_card_new`, delhi. Office: Delhi Food and Supplies Department, circle office

- [ ] **How to apply:** online, in person at <https://edistrict.delhigovt.nic.in/>
- [ ] **Who it is for:** Is the family already on a Delhi ration card?: no
- [ ] **Aadhaar of the applicant:** 1 of: Aadhaar card / e-Aadhaar (download)
- [ ] **Aadhaar of the other family members:** Aadhaar cards of all other family members
- [ ] **Photograph of the head of family:** Passport-size photographs
- [ ] **Latest electricity bill:** Recent electricity bill
- [ ] **Family income certificate:** Family income certificate
- [ ] **Fee:** **unknown**. This does not mean free.
- [ ] **Time:** 45 days (stated by the source)
- [ ] **Visits:** 1 (our estimate). One visit for the family's e-KYC. The page does not count visits.
- [ ] **Limitation:** Only for families who meet the National Food Security Act criteria, and only while Delhi has places left.
- [ ] **Limitation:** An inspector visits the home before the card is issued.
- [ ] **Limitation:** Children under 5 also need a birth certificate.
- [ ] **Limitation:** Families who rent also need a rent agreement and a no-objection certificate from the landlord.
- [ ] **Limitation:** If you live somewhere other than your Aadhaar address, you also need proof of address.
- [ ] **Open question:** The page does not state a fee for a new card.

Sources:

1. [Ration Card FAQ, Delhi Food and Supplies Department](https://fsd.delhi.gov.in/fs/ration-card), Documents for a new card (supports result, eligibility, requires, duration; read 2026-12-29)
   > According to Control Order 2015 time limit is 45 days subject to availability of limit of beneficiaries [...] Aadhaar Card of all family members. Passport size photo of HoF. [...] Residence proof of address if other than Aadhaar address of HoF. Family Income Certificate by the Head of Family (HoF).

### School board certificate

<a id="school_certificate_duplicate_cbse_online"></a>

#### Order a duplicate CBSE certificate or mark sheet online

Rule `school_certificate_duplicate_cbse_online`, national. Office: Central Board of Secondary Education, regional office (online, sent by post)

- [ ] **How to apply:** online at <https://cbseit.in/cbse/web/dads/home.aspx>
- [ ] **Who it is for:** Was the certificate issued by CBSE?: yes
- [ ] **Aadhaar card to upload to CBSE:** 1 of: Aadhaar card / e-Aadhaar (download) / Copy of Aadhaar card
- [ ] **Fee:** Rs 250 to Rs 2000 (stated by the source). Rs 250 up to 5 years after passing, Rs 500 up to 10, Rs 1,000 up to 20 and Rs 2,000 after that. Rs 500 more if urgent.
- [ ] **Time:** 14 days plus the post, whose time is **unknown** (stated by the source). Two weeks from receipt of the application, then post.
- [ ] **Visits:** 0 (stated by the source)
- [ ] **Limitation:** Only for people who passed from a CBSE school. Other boards set their own rules.
- [ ] **Limitation:** The document is sent by post after the two weeks.
- [ ] **Open question:** CBSE's older bye-law asks for an affidavit and a newspaper notice. The 2025 charter lists only the Aadhaar card. Does the portal still ask for them?
- [ ] **Open question:** The fee list is from 2016. The charter says that current fees are on the website, but the portal was unavailable (error 503).

Sources:

1. [Citizen's Charter, CBSE](https://www.cbse.gov.in/cbsenew/documents/Final_Citizen_Charter_09062025.pdf), Page 10, table row "Duplicate Certificates" (supports result, eligibility, requires, duration, procedure; published 2025-06-09; read 2026-12-29)
   > Pass-out from CBSE schools. They can apply online [...] Within two weeks of receipt of application. Document is being sent by post [...] Aadhar card to be uploaded online [...] Year-wise fees are being charged available at CBSE website
2. [Fee for issue of various documents, CBSE](https://www.cbse.gov.in/cbsenew/correction/notice%20of%20fee%20revision_2016.pdf), Items 1 and 5 (supports fee; published 2016-08-19; read 2026-12-29)
   > Upto 5 years from year of passing 250/- (b) More than 5 and upto 10 years from year of passing 500/- (c) More than 10 years and upto 20 years of passing 1000/- (d) More than 20 years from year of passing 2000/-
3. [Press release on the Duplicate Academic Document System, CBSE](https://www.cbse.gov.in/cbsenew/documents/Press%20Release%2025.06.2021%20DADS.pdf) (supports result, visits, procedure; published 2021-06-25; read 2026-12-29)
   > The facility will obviate the human contact and physical presence of the students required so far [...] duplicate marksheets, passing certificate, migration certificate through this online portal.

<a id="school_certificate_duplicate_cbse"></a>

#### Apply to CBSE for a duplicate certificate under the bye-law

Rule `school_certificate_duplicate_cbse`, national. Office: Central Board of Secondary Education, regional office

- [ ] **How to apply:** post, in person
- [ ] **Who it is for:** Was the certificate issued by CBSE?: yes
- [ ] **Affidavit about the loss:** Affidavit about the lost certificate
- [ ] **Newspaper notice about the loss:** Newspaper notice of the loss
- [ ] **Fee:** **unknown**. This does not mean free.
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). The application can be sent to the Board.
- [ ] **Limitation:** Only for CBSE. Other boards set their own rules.
- [ ] **Limitation:** The online service is newer. Try it first.
- [ ] **Open question:** The bye-law is in an archive folder. Is it still in force beside the online service?

Sources:

1. [Examination Bye-Laws, Certification, CBSE (archive)](https://www.cbse.gov.in/cbsenew/Exambylaws_archive/CERTIFICATION.pdf), Bye-law on duplicate certificates (supports result, eligibility, requires; read 2026-12-29)
   > affidavit is filed to that effect before an official not below the rank of a first [...] some leading Newspaper and shall submit the Press Clipping to the Board along with application and the affidavit.

### School mark sheet in DigiLocker

<a id="school_marksheet_digilocker"></a>

#### Get a CBSE mark sheet from DigiLocker

Rule `school_marksheet_digilocker`, national. Office: CBSE through DigiLocker (online)

- [ ] **How to apply:** online at <https://www.digilocker.gov.in/>
- [ ] **Who it is for:** Was the certificate issued by CBSE?: yes
- [ ] **Verified DigiLocker account:** DigiLocker account verified with Aadhaar
- [ ] **Fee:** free (stated by the source)
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). Everything happens online.
- [ ] **Limitation:** A digital mark sheet is not the printed certificate. Ask the office whether it accepts it.
- [ ] **Open question:** Which years does CBSE provide in DigiLocker? No page read gives the earliest year.
- [ ] **Open question:** Which details does DigiLocker ask for, such as the roll number?

Sources:

1. [Frequently Asked Questions, DigiLocker](https://www.digilocker.gov.in/web/about/faq) (supports result, eligibility, requires, fee; read 2026-12-29)
   > Fetch issued documents (e.g., CBSE, Income Tax Department, State Transport Departments). [...] Yes, DigiLocker is completely free for citizens of India

### Voter ID card

<a id="voter_id_replacement"></a>

#### Replace a lost voter ID card with Form 8

Rule `voter_id_replacement`, national. Office: Electoral Registration Officer of your constituency

- [ ] **How to apply:** online, in person at <https://voters.eci.gov.in/>
- [ ] **Who it is for:** Is this person on the electoral roll?: yes
- [ ] **FIR or police report for the lost card:** 1 of: FIR / Delhi Police online Lost Report
- [ ] **Fee:** **unknown**. This does not mean free.
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). The Election Commission describes an online application.
- [ ] **Limitation:** Only for people already on the electoral roll.
- [ ] **Limitation:** If you do not know the EPIC number, give your name, date of birth and address instead.
- [ ] **Limitation:** If you find the old card later, you must return it.
- [ ] **Point to check:** The guideline accepts a "Police report". Delhi Police describes its online Lost Report as a police report used for getting a duplicate document. The rule accepts it for that reason. The officer decides.
- [ ] **Open question:** Is a police report also needed when the card was destroyed in a flood or fire?
- [ ] **Open question:** No page read states a fee for a replacement.
- [ ] **Open question:** The Election Commission promises delivery within 15 days of an update in the roll (18 June 2025), naming new enrolments and changes. Does this cover a replacement without a change?

Sources:

1. [Guidelines for filling up the application Form-8, Election Commission of India](https://voters.eci.gov.in/guidelines/Form-8_en.pdf), Item 6, Application for replacement EPIC without correction (supports result, requires, procedure; read 2026-12-29)
   > appropriate box seeking for a replacement EPIC. He shall return his mutilated/old EPIC or submit a copy of FIR/Police report for lost EPIC.
2. [Voters' Services Portal, Election Commission of India](https://www.eci.gov.in/voters-services-portal) (supports result, eligibility, procedure; read 2026-12-29)
   > If you have lost your EPIC, you can apply for a duplicate one online through the VSP. You will need to provide your EPIC number or your basic information, such as your name, date of birth, and address.

### e-EPIC (digital voter ID)

<a id="voter_id_download"></a>

#### Download the e-EPIC (digital voter ID)

Rule `voter_id_download`, national. Office: Election Commission of India (online)

- [ ] **How to apply:** online at <https://voters.eci.gov.in/>
- [ ] **Who it is for:** Is this person on the electoral roll?: yes
- [ ] **Find your voter record:** 1 of: You know your voter ID (EPIC) number / Voter ID card / Copy of voter ID card
- [ ] **Receive the one-time password:** Mobile number in your voter record
- [ ] **Fee:** **unknown**. This does not mean free.
- [ ] **Time:** **unknown**
- [ ] **Visits:** 0 (our estimate). Everything happens online.
- [ ] **Limitation:** A form reference number works too, but only after a recent application.
- [ ] **Limitation:** If your mobile number is not in the voter record, the page describes an online check of your face, after which you can add it. If that fails, you have to go to the Electoral Registration Officer with a photo ID.
- [ ] **Limitation:** If you do not know the EPIC number, look your name up in the electoral roll. It shows the number.
- [ ] **Open question:** The steps come from the Commission's earlier website and a FAQ of 2021. The current portal could not be read without signing in.
- [ ] **Open question:** No page read states whether the download is free, or whether it is immediate.

Sources:

1. [e-EPIC, Election Commission of India (earlier website)](https://old.eci.gov.in/e-epic/), How to Download e-EPIC (supports result, requires, procedure; read 2026-12-29)
   > Equally valid as a proof of document for voter identification [...] Enter EPIC Number or Form Reference Number Verify the OTP sent on the registered mobile number Click on Download e-EPIC
2. [Voters' Services Portal, Election Commission of India](https://www.eci.gov.in/voters-services-portal) (supports result, eligibility; read 2026-12-29)
   > You can download a digital copy of your EPIC (e-EPIC) online through the VSP.
3. [e-EPIC Frequently Asked Questions, Chief Electoral Officer, Delhi (2021)](https://ceodelhi.gov.in/PDFFolder/2021/e-epicfaqs.pdf), Questions 4, 10 and 12 (supports eligibility, requires, procedure; read 2026-12-31)
   > Q: I lost my EPIC, how can I download e-EPIC? ANS: You can search your name in Electoral Roll [...] note your EPIC number and then download e-EPIC [...] Verify with OTP sent on registered mobile number [...] If Mobile number not registered in Eroll, click on e-KYC to complete the KYC Pass the Face liveness verification Update your mobile number to complete KYC [...] Q: What if eKYC fails? ANS: Visit ERO office along with Photo ID proof and update your mobile number

## Ruled out (2)

Looked into and found not to be a way to recover the document. Never offered to users.

### Aadhaar card

<a id="aadhaar_enrol_again"></a>

#### Enrol again after losing an Aadhaar card

Rule `aadhaar_enrol_again`, national. Office: Aadhaar enrolment centre

- [ ] **Why it is ruled out:** UIDAI rejects a second enrolment. A lost card is recovered through the existing record.

Sources:

1. [Aadhaar Enrolment, UIDAI](https://uidai.gov.in/en/aadhaar-enrolment) (supports result; read 2026-12-29)
   > You need to enrol only once, as multiple enrolments will result in rejections unless it is advised by UIDAI.

### e-PAN (digital PAN card)

<a id="pan_instant_epan_for_lost_card"></a>

#### Get an Instant e-PAN through Aadhaar after losing a PAN card

Rule `pan_instant_epan_for_lost_card`, national. Office: Income Tax Department e-Filing portal

- [ ] **Why it is ruled out:** The Income Tax Department says that Instant e-PAN is only for people who were never given a PAN.

Sources:

1. [FAQs on ePAN, Income Tax Department](https://www.incometax.gov.in/iec/foportal/sites/default/files/2026-01/FAQ%20on%20e-PAN.pdf), Question 1 (supports result; read 2026-12-29)
   > I have a PAN but I have lost it. Can I get a new e-PAN through Aadhaar? Resolution: No. This service can only be used if you do not have a PAN, but have a valid Aadhaar and your KYC details are updated.
