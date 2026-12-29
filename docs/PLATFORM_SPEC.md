# 1. PROJECT OVERVIEW

MediGuard is an AI-powered web application designed to identify potential counterfeit medicines, provide reliable medicine information, compare medicine prices and help users investigate the availability of specialized medicines.

The platform combines computer vision, OCR, medicine reference databases, QR scanning, product information retrieval and professional review workflows.

### Primary Objectives

- Identify potential inconsistencies in medicine packaging using AI.
- Verify medicine information through QR codes.
- Provide comprehensive medicine information through a searchable database.
- Compare prices of equivalent medicines from different manufacturers.
- Help users discover rare-disease-related medicines and investigate their availability in India and internationally.
- Allow users to submit suspicious medicine packages for professional review.
- Provide centralized medicine reference and data management.

---

# 2. FINAL USER ROLES

MediGuard will have three registered user roles and public guest access.

| Role | Description |
|---|---|
| Guest User | Accesses all public medicine-related features without registration. |
| Consumer | Registered user who can submit and track expert review requests. |
| Healthcare Professional | Reviews suspicious medicine packages and responds to consumers. |
| Administrator | Manages users, professionals, medicines, databases and system activities. |

### Important Registration Rule

Normal medicine-related functionalities must not require registration.

A guest user can:
- Perform AI medicine verification.
- Use the QR scanner.
- Search medicine information.
- Search rare-disease-related medicines.
- Access price comparison after verification.

Registration/login is required only when a user wants to submit an Expert Review Request.

After registration, the user gets a dashboard to track review requests and receive professional responses.

The Pharmacist module must be removed completely, including database roles, permissions, routes, registration options and dashboards.

---

# 3. COMPLETE MODULE STRUCTURE

MediGuard will have the following main features:

| No. | Feature | Access |
|---|---|---|
| 1 | AI Medicine Verification | Public |
| 2 | Medicine Price Comparison | After AI verification |
| 3 | Expert Review Request | After suspicious AI verification; registration required |
| 4 | Medicine QR Scanner | Public |
| 5 | Medicine Information Search | Public |
| 6 | Rare Disease-Related Medicine Finder | Separate section within Medicine Search |
| 7 | Consumer Dashboard | Registered Consumer |
| 8 | Healthcare Professional Dashboard | Healthcare Professional |
| 9 | Admin Dashboard | Administrator |

All medicine-related modules should share the central medicine database wherever appropriate.

---

# 4. MODULE 1 – AI MEDICINE VERIFICATION

### Purpose

The primary feature of MediGuard is AI-based medicine packaging analysis.

Users can upload an image of a medicine package or capture one using their device camera.

The system analyses the package and checks available information against registered medicine reference records.

### 4.1 User Interface

Create a separate page named **AI Medicine Verification**.

Include:

- Upload Medicine Image.
- Capture Using Camera.
- Image Preview.
- Remove/Replace Image.
- Image Quality Assessment.
- Start Verification button.
- Processing Status.

Allow users to upload images of medicine boxes, tablet strips, bottles and other medicine packaging.

### 4.2 AI Processing Pipeline

**A. Image Processing – OpenCV**

- Validate image type and size.
- Correct image orientation.
- Resize and preprocess images.
- Detect poor-quality images.
- Prepare images for AI analysis.

**B. Object Detection – YOLOv8**

- Detect the medicine package.
- Identify relevant package regions.
- Locate areas containing printed information.
- Extract relevant image regions for further processing.

**C. OCR – Text Extraction**

Extract available information:

- Medicine name.
- Brand name.
- Manufacturer.
- Batch number.
- Manufacturing date.
- Expiry date.
- Printed product information.

**D. CNN – Visual Analysis**

Use EfficientNetB0 or ResNet50, with final model selection based on dataset evaluation.

Analyze visual characteristics of the packaging against properly labelled reference data.

**E. Medicine Database Matching**

Compare extracted information with registered medicine and batch records.

Check:
- Medicine name.
- Manufacturer.
- Batch number.
- Manufacturing date.
- Expiry date.
- Available reference information.

**F. Evidence Aggregation**

Combine AI analysis, OCR results, image quality, package detection and database matching.

The backend must calculate the final verification status using documented rules.

### 4.3 Verification Results

Display three possible outcomes.

| Status | Description |
|---|---|
| APPEARS_GENUINE | Available verification checks are consistent with reference information. |
| SUSPICIOUS | One or more material inconsistencies require further investigation. |
| UNABLE_TO_VERIFY | Insufficient evidence for a reliable screening conclusion. |

The result page must display:

- Verification status.
- Medicine name.
- Manufacturer.
- Batch number.
- Manufacturing date.
- Expiry date.
- OCR-extracted information.
- Database matching details.
- Visual analysis information.
- Suspicious indicators.
- AI analysis explanation.
- Verification date.
- Unique Verification ID.

Do not present an AI score as a confirmed probability of authenticity.

### 4.4 Options After Verification

After verification, provide:

1. View Complete Verification Details.
2. Compare Medicine Prices.
3. Request Expert Review – only when the result is SUSPICIOUS.

Price Comparison and Expert Review must be separate functionalities.

---

# 5. MODULE 2 – MEDICINE PRICE COMPARISON

### Purpose

This feature allows users to compare the prices of equivalent medicines from different pharmaceutical companies.

It must be directly connected to AI Medicine Verification.

### 5.1 Where It Appears

After completing AI verification, display:

**Compare Medicine Prices**

When clicked, open a separate price comparison page using the medicine identified during the verification process.

The user must not have to search for the medicine again.

### 5.2 Medicine Matching

The comparison engine must identify equivalent products using:

- Same active ingredients.
- Same strength of each ingredient.
- Same dosage form.
- Same route of administration.
- Same release type, where applicable.

Do not show different strengths, different dosage forms or combination medicines as exact matches.

### 5.3 Comparison Results

Display approximately 5–10 medicines in total, including the originally scanned medicine.

Each result must contain:

| Field | Information |
|---|---|
| Medicine Name | Brand/product name |
| Generic Name | Active ingredient |
| Composition | All active ingredients and strengths |
| Manufacturer | Pharmaceutical company |
| Dosage Form | Tablet, capsule, syrup, etc. |
| Pack Size | Number of units or quantity |
| MRP | Maximum retail price |
| Unit Price | Price per tablet/capsule/ml, where calculable |
| Source | Price information source |
| Last Updated | Last verified date |

### 5.4 Comparison Interface

Highlight the original scanned medicine using a **Scanned Medicine** badge.

Display:
- Scanned medicine price.
- Lowest-priced matching medicine.
- Highest-priced matching medicine.
- Potential savings.
- Price comparison chart.
- Product details.

The scanned product must count towards the 5–10 total results.

If fewer than five exact matches exist, display the available matches rather than unrelated products.

### 5.5 Price Dataset Sources

Use:
- NPPA Pharma Sahi Daam.
- NPPA official pricing notifications.
- Pradhan Mantri Bhartiya Janaushadhi product information.
- Verified manufacturer price records.
- ABDM Drug Registry for medicine identification and matching.

NPPA provides separate market-price and ceiling-price information. These must not be treated as interchangeable.

Do not fabricate prices or imply that a listed price proves current pharmacy stock.

---

# 6. MODULE 3 – EXPERT REVIEW REQUEST

### Purpose

Allow users to submit suspicious medicine packaging to a Healthcare Professional for manual examination.

This feature is integrated directly into AI Medicine Verification.

### 6.1 Where It Appears

When AI verification returns SUSPICIOUS, show:

**Request Expert Review**

Supporting message:

"Concerned about this medicine? Submit the package for professional review."

### 6.2 Guest User Workflow

**Step 1:** Guest uploads the medicine image.

**Step 2:** AI verification is completed.

**Step 3:** The result is displayed as SUSPICIOUS.

**Step 4:** User clicks Request Expert Review.

**Step 5:** Registration/Login page opens.

Registration collects:
- Full name.
- Email address.
- Password.
- Contact number (optional).

**Step 6:** After successful registration/login, automatically continue the pending expert review submission.

The user must not upload the image again or repeat the verification.

**Step 7:** Generate a unique Expert Review ID.

Registration is required only for submitting and tracking this review service.

### 6.3 Information Sent to Healthcare Professional

The following information must be securely available to the assigned professional:

- Original medicine package image.
- Medicine name.
- Manufacturer information.
- Batch number.
- Manufacturing date.
- Expiry date.
- OCR-extracted text.
- AI verification result.
- CNN analysis details.
- YOLO detection information.
- Database matching results.
- Suspicious indicators.
- Complete AI verification report.
- Submission date.
- Consumer details relevant to the request.

### 6.4 Healthcare Professional Review

Create a separate dashboard section named:

**Expert Review Requests**

Display:

| Information | Description |
|---|---|
| Review ID | Unique request number |
| Medicine Name | Detected medicine |
| User Name | Submitted by |
| AI Status | Original AI result |
| Date | Submission date |
| Status | Review progress |

When a professional opens a request, display:

**A. Medicine Package**
- Original package image.
- Zoom and inspection functionality.
- Extracted medicine details.

**B. AI Verification Report**
- AI result.
- OCR output.
- Detection details.
- Visual analysis.
- Reference matching.
- Suspicious indicators.

**C. Expert Observations**

Provide input fields for:
- Package observations.
- Identified discrepancies.
- Professional assessment.
- Recommendations or precautions.
- Additional remarks.

Provide:
- Save Draft.
- Send Response to User.

The Healthcare Professional must not modify the original AI result.

### 6.5 Consumer Dashboard – My Expert Reviews

After registering to request an expert review, the consumer gets access to a dashboard.

Create a separate section:

**My Expert Reviews**

Display:

| Review ID | Medicine | Status | Date |
|---|---|---|---|
| MR-1001 | Medicine A | IN_REVIEW | Date |
| MR-1002 | Medicine B | RESPONSE_SENT | Date |

When a user opens a completed request, display:

- Original medicine image.
- Original AI report.
- Expert observations.
- Professional assessment.
- Recommendations.
- Additional remarks.
- Professional name and designation.
- Review completion date.

### 6.6 Review Status

| Status | Description |
|---|---|
| PENDING | Submitted successfully. |
| ASSIGNED | Assigned to a professional. |
| IN_REVIEW | Professional is examining the case. |
| RESPONSE_SENT | Professional has submitted a response. |
| CLOSED | Review process completed. |

### 6.7 Notifications

Notify consumers when:
- The request is received.
- A professional is assigned.
- Review begins.
- A response is sent.
- The request is closed.

### 6.8 Admin Review Management

Admin must be able to:
- View all expert review requests.
- Assign requests to Healthcare Professionals.
- Reassign requests.
- Monitor pending requests.
- View completed reviews.
- Track professional activity.
- Monitor response status.
- Approve and manage Healthcare Professional accounts.

Only approved Healthcare Professionals can access assigned requests and submit responses.

---

# 7. MODULE 4 – MEDICINE QR SCANNER

### Purpose

A separate feature that allows users to scan QR codes printed on medicine packaging and retrieve registered medicine information.

### 7.1 User Interface

Create a page named:

**Medicine QR Scanner**

Provide:

- Open Camera Scanner.
- Upload QR Image.
- Scan QR Code.
- Decoded Information.
- Medicine Details.
- QR Verification Status.

### 7.2 Scanning Workflow

1. User opens the scanner.
2. User scans a medicine QR code or uploads an image.
3. The system detects and decodes the QR code.
4. It identifies the QR format.
5. It extracts product identification information.
6. It checks the information against MediGuard's reference database.
7. It displays medicine details and matching status.

Support structured medicine QR information and GS1-compatible product identifiers or Digital Links where applicable.

### 7.3 Medicine Information Display

Display available information:

- Medicine name.
- Generic name.
- Brand name.
- Manufacturer.
- Composition.
- Strength.
- Dosage form.
- Batch number.
- Manufacturing date.
- Expiry date.
- Product identification code.
- Decoded QR content.

### 7.4 QR Result Status

| Status | Description |
|---|---|
| VERIFIED_INFORMATION | Information matches an available reference record. |
| UNREGISTERED_CODE | No matching reference exists. |
| INFORMATION_MISMATCH | Decoded information conflicts with the reference. |
| UNABLE_TO_VERIFY | QR information is unreadable or insufficient. |

A QR code match alone must not be considered proof of authenticity.

### 7.5 Healthcare Professional Access

Healthcare Professionals should have access to:
- QR scanning.
- Complete decoded information.
- Medicine reference details.
- Batch information.
- QR discrepancy reports.

### 7.6 Admin QR Management

Create a separate Admin section named **QR & Medicine Management**.

Admin can:
- Add medicine QR identifiers.
- Associate identifiers with medicines.
- Associate QR records with batches or serialized products.
- Update QR information.
- View QR scan history.
- Review unregistered codes.
- Investigate reported QR discrepancies.

---

# 8. MODULE 5 – MEDICINE INFORMATION SEARCH

### Purpose

Users can search for medicines by typing their names and access comprehensive available medicine information.

This module must be independent of QR scanning and AI verification.

### 8.1 Search Interface

Create a page named:

**Medicine Information Search**

Features:
- Search by medicine name.
- Search by brand name.
- Search by generic name.
- Search by active ingredient.
- Partial search.
- Autocomplete suggestions.
- Search result list.
- Individual medicine detail page.

### 8.2 Medicine Details

Display information in organized sections.

**A. Basic Information**
- Medicine name.
- Brand name.
- Generic name.
- Manufacturer.
- Manufacturer address, where available.
- Composition.
- Active ingredients.
- Strength.
- Dosage form.
- Therapeutic category.

**B. Medical Information**
- Approved uses and indications.
- Mechanism of action.
- Common side effects.
- Precautions.
- Contraindications.
- Known drug interactions.
- Storage requirements.
- Prescription classification, where verified.

**C. Product Information**
- Available package sizes.
- Available strengths.
- Manufacturer details.
- Product reference information.

**D. Source Information**
- Information source.
- Official reference link.
- Last updated date.

The system must display only supported information and distinguish approved indications from general educational information.

---

# 9. MODULE 6 – RARE DISEASE-RELATED MEDICINE FINDER

### Purpose

Add a separate section inside Medicine Information Search dedicated to specialized medicines used for treating rare diseases.

The purpose is to help users identify difficult-to-find medicines and investigate where they are approved, marketed or potentially obtainable in India and internationally.

**Important: This is a medicine search feature, NOT a disease search feature.**

Users primarily search for medicines, not diseases.

### 9.1 Separate Interface

Inside Medicine Information Search, create two separate sections:

**Section A – General Medicine Search**

For ordinary and commonly used medicines.

**Section B – Rare Disease-Related Medicines**

For specialized medicines associated with rare-disease treatment.

Keep the interface and search results separate.

### 9.2 Medicine Search

Allow users to:

- Search using medicine name.
- Search using generic name.
- Search using brand name.
- Search using active ingredient.
- Browse a curated list of rare-disease-related medicines.
- Filter by manufacturer.
- Filter by country.
- Filter by availability status.

### 9.3 Rare Medicine Details

When the user selects a medicine, display:

- Medicine name.
- Generic name.
- Brand names.
- Active ingredients.
- Strength.
- Dosage form.
- Manufacturer.
- Associated rare-disease indications.
- Approved treatment indications.
- Available product information.
- Regulatory approval information.
- Official references.
- Last updated date.

The rare-disease association must come from reliable medicine reference records.

### 9.4 Country-Wise Medicine Availability

This is the primary feature of this module.

For every medicine, display separate information for India and other countries.

**A. Availability in India**

Display:
- Indian regulatory approval status.
- Known Indian brand names.
- Manufacturer or authorized importer.
- Marketing authorization information.
- Verified distribution/supply information, where available.
- Official product links.
- Relevant procurement or patient-support information.

**B. International Availability**

Display:
- Country.
- Medicine name.
- Brand name.
- Generic name.
- Manufacturer.
- Marketing authorization holder.
- Regulatory approval status.
- Official medicine information.
- Verified supply information, where available.
- Official reference links.

### 9.5 Availability Status

Use the following labels:

| Status | Meaning |
|---|---|
| APPROVED_IN_COUNTRY | Official regulatory approval is recorded. |
| MARKETED | Reliable source indicates the medicine is marketed. |
| SUPPLY_CONFIRMED | A reliable source confirms an authorized supply/distribution channel. |
| SUPPLY_NOT_CONFIRMED | Approval or marketing information exists, but current supply is unconfirmed. |
| INVESTIGATIONAL | Medicine is in clinical investigation or development. |
| ORPHAN_DESIGNATED | The medicine has orphan designation, not necessarily market approval. |
| NOT_APPROVED_IN_SOURCE | The checked regulatory source does not show approval. |
| STATUS_UNKNOWN | Insufficient information is available. |

Do not confuse:
- Orphan drug designation.
- Regulatory approval.
- Commercial marketing.
- Distribution.
- Current pharmacy stock.

These must be separate fields.

### 9.6 Data Sources

Use the following sources:

| Source | Purpose |
|---|---|
| Orphanet / Orphadata | Rare-disease-related medicine associations and medicinal products. |
| CDSCO | Indian new-drug approval records. |
| ABDM Drug Registry | Indian medicine identification and standardized references. |
| US FDA | Orphan drug designation and approval information. |
| EMA | European medicine authorization and product information. |
| ClinicalTrials.gov | International investigational medicine records. |
| CTRI | Indian clinical trial information. |
| Official manufacturer websites | Product and authorized supply information. |

Orphanet is particularly relevant because its medicine inventory includes products at different stages of development, including products that have not received marketing authorization. Its dataset access and reuse terms must be followed.

FDA orphan designation must not be presented as FDA marketing approval.

EMA's centralized medicine database must not be presented as a complete directory of every nationally authorized medicine in Europe.

### 9.7 Rare Medicine Admin Management

Create an Admin section called:

**Rare Disease Medicine Database**

Admin can:
- Add rare-disease-related medicines.
- Update generic names and ingredients.
- Add brand information.
- Maintain associated rare-disease indications.
- Add country-wise regulatory status.
- Add manufacturers and authorized importers.
- Update distribution information.
- Maintain official source URLs.
- Import verified CSV/Excel datasets.
- Maintain last verified dates.

---

# 10. MODULE 7 – CONSUMER DASHBOARD

This dashboard is provided to users who register to request expert reviews.

### Dashboard Overview

Display:
- Total review requests.
- Pending requests.
- Reviews in progress.
- Completed reviews.
- Recent notifications.

### My Expert Reviews

- View submitted requests.
- Open review details.
- See original AI verification results.
- Track review progress.
- Read Healthcare Professional responses.
- View review history.

### Notifications

- Request status updates.
- Professional assignments.
- Completed reviews.
- Professional responses.

Do not make registration mandatory for the other public features.

---

# 11. MODULE 8 – HEALTHCARE PROFESSIONAL DASHBOARD

Create a separate role-based dashboard.

### 11.1 Dashboard Overview

Display:
- Total assigned requests.
- Pending requests.
- Reviews in progress.
- Completed reviews.
- Recent activity.

### 11.2 Expert Review Requests

- View assigned review requests.
- Open original medicine images.
- Inspect AI verification details.
- View OCR results.
- View visual analysis.
- Examine suspicious indicators.
- Add professional observations.
- Save drafts.
- Submit responses.

### 11.3 Review History

- View previously completed reviews.
- View submitted observations.
- View response dates.
- View request history.

Healthcare Professionals must only access their assigned cases.

### 11.4 Medicine Information Access

Healthcare Professionals can also use:
- Medicine Information Search.
- Rare Disease-Related Medicine Finder.
- QR Scanner.
- Price Comparison.

These features should provide the same reference information, with additional detailed reference data where appropriate.

---

# 12. MODULE 9 – ADMIN DASHBOARD

The administrator manages the entire platform.

Create separate pages for the following sections.

### 12.1 User Management

- View Consumers.
- View Healthcare Professionals.
- Approve professional registrations.
- Add/edit/deactivate users.
- Manage roles and permissions.

### 12.2 Medicine Database Management

- Add medicines.
- Edit medicines.
- Manage generic names.
- Manage compositions.
- Manage manufacturers.
- Manage dosage forms and strengths.
- Manage batches.

### 12.3 QR & Medicine Management

- Manage QR records.
- Associate QR codes with medicines and batches.
- View scanning records.
- Review discrepancies.

### 12.4 Medicine Information Management

- Maintain medicine profiles.
- Update ingredients.
- Maintain approved uses.
- Update precautions.
- Manage reference sources.

### 12.5 Rare Disease Medicine Management

- Manage rare-disease-related medicines.
- Maintain medicine-indication relationships.
- Maintain country-wise approval records.
- Update manufacturer information.
- Update availability and supply references.
- Monitor outdated records.

### 12.6 Price Management

- Maintain medicine price records.
- Import price datasets.
- Update manufacturer prices.
- Maintain pricing source references.
- Manage expired price records.

### 12.7 Expert Review Management

- View all submitted requests.
- Assign Healthcare Professionals.
- Reassign cases.
- Monitor review progress.
- View completed responses.
- Manage professional review activity.

### 12.8 Flagged Reports

- View suspicious medicine reports.
- Investigate flagged records.
- Add administrative remarks.
- Update report status.

### 12.9 Analytics and Audit Logs

Display:
- Total verification requests.
- Verification result distribution.
- QR scans.
- Medicine searches.
- Price comparisons.
- Expert review statistics.
- User activity.
- Database update activity.

Maintain administrative audit logs.

---

# 13. DATABASE STRUCTURE

The original project documentation defines six relational tables:

1. users
2. medicines
3. medicine_batches
4. verifications
5. verification_details
6. flagged_reports

These should remain the foundation of the database, with extensions for the new features.

The original documentation uses MySQL/InnoDB and foreign-key relationships to maintain relational integrity.

### 13.1 Original Tables

| Table | Purpose |
|---|---|
| users | Registered user details and roles. |
| medicines | Medicine master records. |
| medicine_batches | Batch numbers and manufacturing/expiry information. |
| verifications | Uploaded images and AI results. |
| verification_details | OCR, YOLO, CNN and database matching output. |
| flagged_reports | Suspicious reports and administrative review. |

### 13.2 Medicine Information Tables

| Table | Purpose |
|---|---|
| medicine_ingredients | Active ingredients and strengths. |
| medicine_information | Uses, side effects, precautions and other information. |
| medicine_interactions | Known drug interactions. |

### 13.3 QR Scanner Tables

| Table | Purpose |
|---|---|
| medicine_qr_codes | Registered QR identifiers and product references. |
| qr_scan_history | QR scanning activity and results. |

### 13.4 Price Comparison Tables

| Table | Purpose |
|---|---|
| medicine_price_records | Brand, manufacturer, pack size and prices. |
| price_comparison_history | Comparisons associated with verification records. |

### 13.5 Rare Disease Medicine Tables

| Table | Purpose |
|---|---|
| rare_disease_medicines | Specialized medicines and their rare-disease indications. |
| medicine_country_status | Country-specific regulatory and marketing information. |
| medicine_availability_records | Verified supply and distribution information. |

### 13.6 Expert Review Tables

| Table | Purpose |
|---|---|
| expert_review_requests | Consumer-submitted review requests. |
| expert_review_responses | Healthcare Professional observations and responses. |
| expert_review_activity | Status and assignment history. |

### 13.7 Supporting Tables

| Table | Purpose |
|---|---|
| data_sources | Source details, URLs and licenses. |
| data_sync_logs | Dataset import and update history. |
| notifications | User and professional notifications. |

### Important Database Changes

**Guest verification support**

The original `verifications.user_id` must become nullable so guest users can perform AI verification.

Store a secure temporary verification reference that can be associated with the user's account when they register to request an expert review.

**Role changes**

The updated user roles must be:

- CONSUMER
- HEALTHCARE_PROFESSIONAL
- ADMIN

Remove PHARMACIST completely.

**Expert Review separation**

Keep `flagged_reports` for general suspicious reports and administration.

Use a separate `expert_review_requests` table for Healthcare Professional review workflows.

**Data integrity**

- Use foreign keys.
- Add indexes.
- Prevent duplicate medicine records.
- Maintain medicine ingredient relationships.
- Store source references.
- Maintain last-updated timestamps.
- Keep original AI results immutable after verification.

---

# 14. DATASET AND DATA SOURCE PLAN

Different services require different datasets.

| Feature | Recommended Data Source |
|---|---|
| Medicine master database | ABDM Drug Registry |
| Medicine composition | ABDM and verified medicine reference records |
| Medicine regulatory approval | CDSCO |
| AI packaging images | Labelled medicine packaging dataset |
| OCR training/testing | Annotated medicine packaging text |
| QR scanner | GS1-compatible QR samples and verified identifiers |
| Price comparison | NPPA, Jan Aushadhi and verified price records |
| Rare medicine associations | Orphanet / Orphadata |
| Indian rare medicine regulatory status | CDSCO |
| International orphan drug information | FDA and EMA |
| Clinical investigation | ClinicalTrials.gov and CTRI |
| Manufacturer distribution | Official manufacturer information |

### Important

There is no single dataset that provides all medicine details, QR identifiers, prices and live availability.

MediGuard should combine multiple permitted reference sources and maintain its own structured MySQL database.

Every imported dataset must retain:
- Original source.
- Import date.
- Last update date.
- Licensing information.
- Verification status.

---

# 15. TECHNOLOGY STACK

| Component | Technology |
|---|---|
| Frontend | React.js |
| Frontend Styling | HTML5, CSS3 and JavaScript |
| Routing | React Router |
| Backend | Python |
| API Framework | FastAPI |
| Database | MySQL / InnoDB |
| Object Detection | YOLOv8 |
| OCR | Selected OCR engine |
| CNN | EfficientNetB0 or ResNet50 |
| Image Processing | OpenCV and NumPy |
| Data Processing | Pandas |
| Authentication | JWT/session authentication and secure password hashing |
| Charts | React charting library |
| QR Decoding | QR/GS1-compatible decoding library |
| Reports | PDF generation library |
| File Storage | Protected local storage for development |

The original documentation leaves the OCR engine, final CNN architecture, weights and thresholds to be selected during implementation. Retain that approach until actual model evaluation is completed.

---

# 16. APPLICATION DIRECTORY STRUCTURE

```text
mediguard/
│
├── frontend/
│   └── src/
│       ├── components/
│       ├── layouts/
│       ├── pages/
│       │   ├── home/
│       │   ├── verification/
│       │   ├── price-comparison/
│       │   ├── qr-scanner/
│       │   ├── medicine-search/
│       │   ├── rare-medicines/
│       │   ├── expert-review/
│       │   ├── consumer-dashboard/
│       │   ├── professional-dashboard/
│       │   └── admin-dashboard/
│       │
│       ├── services/
│       ├── context/
│       ├── hooks/
│       └── utils/
│
├── backend/
│   └── app/
│       ├── auth/
│       ├── routes/
│       │   ├── verification.py
│       │   ├── price_comparison.py
│       │   ├── qr_scanner.py
│       │   ├── medicines.py
│       │   ├── rare_medicines.py
│       │   ├── expert_reviews.py
│       │   ├── consumer.py
│       │   ├── professionals.py
│       │   └── admin.py
│       │
│       ├── services/
│       │   ├── detection.py
│       │   ├── ocr.py
│       │   ├── classifier.py
│       │   ├── matching.py
│       │   ├── verification.py
│       │   ├── qr_decoder.py
│       │   ├── pricing.py
│       │   ├── rare_medicines.py
│       │   └── expert_review.py
│       │
│       ├── models/
│       ├── schemas/
│       ├── database/
│       ├── notifications/
│       └── storage/
│
├── model_weights/
│
├── database/
│   ├── schema.sql
│   ├── seed_medicines.sql
│   ├── seed_qr_data.sql
│   ├── seed_price_data.sql
│   └── seed_rare_medicines.sql
│
├── datasets/
│   ├── medicine_images/
│   ├── annotated_ocr/
│   ├── qr_samples/
│   ├── medicine_reference/
│   ├── medicine_prices/
│   └── rare_medicines/
│
├── tests/
├── requirements.txt
├── .env.example
└── README.md
```

---

# 17. COMPLETE USER WORKFLOWS

### Workflow 1 – AI Verification

User → Upload Package → AI Processing → Verification Result → View Analysis → Compare Medicine Prices.

When suspicious:

User → Request Expert Review → Register/Login → Submit Original Verification → Healthcare Professional Receives Request → Reviews Package → Sends Observations → Consumer Receives Response.

### Workflow 2 – Medicine QR Scanner

User → Open QR Scanner → Scan/Upload QR → Decode Information → Match Medicine Database → Display Medicine Details and QR Status.

### Workflow 3 – General Medicine Search

User → Medicine Information Search → Enter Medicine Name → Select Medicine → View Complete Medicine Information.

### Workflow 4 – Rare Disease-Related Medicine Search

User → Medicine Information Search → Select Rare Disease-Related Medicines → Search/Browse Medicine → Select Medicine → View Associated Rare-Disease Indications → View India and International Approval/Supply Information.

### Workflow 5 – Price Comparison

User → AI Verification Completed → Compare Medicine Prices → Identify Exact Composition Matches → Display 5–10 Matching Medicines → Compare Prices.

### Workflow 6 – Expert Review

User → Suspicious AI Result → Request Expert Review → Registration/Login → Submit Request → Professional Receives Case → Professional Adds Observations → Sends Response → User Receives Notification → Reads Response in Dashboard.

### Workflow 7 – Administration

Admin → Manage Users → Manage Professionals → Maintain Medicine Database → Manage QR Records → Update Prices → Maintain Rare Medicine Information → Assign Review Requests → Monitor Reports and Activity.

---

# 18. SYSTEM-WIDE REQUIREMENTS

1. All public medicine features must work without registration.
2. Registration is mandatory only for submitting and tracking an Expert Review Request.
3. Preserve the original AI verification when redirecting a guest to registration.
4. Price Comparison must only be accessible after AI verification.
5. Include the originally scanned medicine in price comparisons.
6. Only show exact composition/formulation matches.
7. Limit price comparison results to 5–10 products.
8. QR scanning and medicine searches must use the same trusted reference database wherever applicable.
9. Rare Disease-Related Medicine Search must focus on medicines, not disease-based searching.
10. Country-wise medicine approval and supply information must be shown separately.
11. Do not claim current medicine stock without a reliable live inventory source.
12. Healthcare Professionals can only access assigned expert review requests.
13. Consumers can only access their own expert review submissions.
14. Admin has complete management permissions.
15. No Pharmacist module should remain anywhere.
16. AI results must remain separate from Healthcare Professional observations.
17. All imported medicine information must have source references.
18. Backend authorization must protect all restricted operations.
19. Store images securely.
20. Never fabricate medicine prices, approvals, stock information or AI accuracy.
21. All modules must be connected to actual backend and database operations.
22. Seed data must be clearly labelled as demonstration data.
23. Add integration tests for all major workflows.

---

# 19. DEVELOPMENT PRIORITY

Develop the project in the following order:

| Phase | Implementation |
|---|---|
| Phase 1 | Database redesign, guest access, authentication and role management |
| Phase 2 | Central medicine reference database |
| Phase 3 | Medicine Information Search |
| Phase 4 | AI Medicine Verification |
| Phase 5 | Medicine QR Scanner |
| Phase 6 | Medicine Price Comparison |
| Phase 7 | Rare Disease-Related Medicine Finder |
| Phase 8 | Expert Review Request workflow |
| Phase 9 | Consumer and Healthcare Professional dashboards |
| Phase 10 | Admin dashboard and database management |
| Phase 11 | Notifications, security, testing and integration |

---

# 20. FINAL PROJECT IDENTITY

**MediGuard – AI-Based Counterfeit Medicine Detection & Medicine Information Platform**

The final application will include:

1. AI Medicine Verification.
2. Post-verification Medicine Price Comparison.
3. Post-verification Expert Review Request.
4. Medicine QR Scanner.
5. Medicine Information Search.
6. Rare Disease-Related Medicine Finder.
7. Consumer Dashboard.
8. Healthcare Professional Dashboard.
9. Admin Dashboard.

All features must function as one integrated application using a shared MySQL reference database, independent modules, clear permissions and secure backend APIs.

The project must be delivered as a functional web application, not merely a collection of frontend screens or static demonstrations.
