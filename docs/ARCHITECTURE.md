# How MediGuard is built

## Parts

```mermaid
flowchart LR
    browser["Browser<br/>React website"]
    subgraph docker["Docker Compose"]
        nginx["frontend<br/>nginx: website files, passes /api on"]
        subgraph private["Private network, no way out to the internet"]
            api["backend<br/>FastAPI and the models"]
            db[("mysql<br/>MySQL 8.4, 27 tables")]
            photos[["uploads volume<br/>private photos"]]
            migrate["migrate<br/>runs once per start:<br/>tables, official data, sample data"]
        end
    end
    weights[["model_weights<br/>read only"]]
    google["Google Gemini, openFDA, Wikipedia<br/>only with a key and KEEP_OFFLINE=false"]

    browser -- "port 5173" --> nginx
    nginx -- "/api" --> api
    api -- "account that cannot change tables" --> db
    api --> photos
    migrate -- "account that can change tables" --> db
    weights --> api
    api -. "optional" .-> google
```

`START-MEDIGUARD.bat` runs the same API and website on the computer itself, with the MySQL of `docker-compose.yml`.

## What happens to a photo

```mermaid
flowchart TD
    upload["Upload<br/>JPEG or PNG, up to 10 MB"] --> safe["Make it safe<br/>check the content, remove location data,<br/>turn upright"]
    safe --> quality{"Quality score<br/>large enough and some contrast?"}
    quality -- no --> unable["UNABLE_TO_VERIFY<br/>with a tip for a better photo"]
    quality -- yes --> detect["Find the package<br/>trained YOLOv8n, else the general model,<br/>else where the print is"]
    detect --> read["Read the QR code and the print<br/>name, strength, manufacturer, batch number, dates"]
    read --> look["Visual model and Gemini<br/>skipped, and said so, when not set up"]
    look --> form["The form is filled in<br/>nothing is saved so far"]
    form -- "the person corrects it and sends it" --> match["Compare with the records"]
    match --> rules{"Decision rules"}
    rules -- "clear print differs from the record" --> suspicious["SUSPICIOUS"]
    rules -- "name, batch number and expiry date match,<br/>and nothing else speaks against it" --> genuine["APPEARS_GENUINE"]
    rules -- "anything else, such as a blurry photo or no record" --> unable
```

`POST /api/verifications/preview` goes as far as the form. `POST /api/verifications` takes the photo again together with
the form and does everything. The second request does not read the photo a second time: for ten minutes the API
remembers what it read, under a fingerprint of the file.

The visual score and Gemini can only hold back `APPEARS_GENUINE`. Neither can make a package `SUSPICIOUS` or genuine alone.
A QR code that names another batch than the print makes it `SUSPICIOUS`, if the record confirms the print and the photo is
sharp. A code never speaks for a package. A detail that was typed in and fits the record, where clear print does not, gives
`UNABLE_TO_VERIFY`.

`services/headline.py` puts the reason of an answer into one sentence with a next step. `services/ingredients.py` finds
the active ingredients in the print. Neither changes the answer.

When a model breaks or the database does not answer, nothing is saved and the website says that nothing was
verified and offers to try again.

## One set of medicine records

```mermaid
flowchart LR
    records[("Medicine records<br/>medicines, batches, ingredients,<br/>information, prices, codes, rare diseases")]
    admin["Administration<br/>forms, CSV and Excel files"] --> records
    records --> verify["AI Medicine Verification"]
    verify --> prices["Compare Medicine Prices"]
    records --> prices
    records --> scan["Medicine QR Scanner"]
    records --> search["Medicine Information Search<br/>and rare disease medicines"]
    search --> prices
    verify -- "SUSPICIOUS" --> review["Expert review"]
    review --> answer["Answer of the clinician,<br/>next to the unchanged AI report"]
```

- **The result of a verification does not depend on the catalogue.** It is decided by the batch records alone, as above. Which
  medicine it is, for the prices, is found separately and only by an exact match.
- **Two products are compared only when their `formulation_key` is the same**: active ingredients, strengths, form, route and
  release type. If one of these is unknown, nothing is compared.
- **Two medicines are suggested**: the two others with the lowest price for one unit. The price is the only reason, and the page says so. An
  invented product is never suggested for a real one.
- **A code read by the camera is decoded in the browser** (zxing-wasm). A photo of a code is decoded by the API with the same library,
  and is not kept.
- **Every record names its source**, with the date of the source and the day it was last compared with it.

## An expert review

```mermaid
stateDiagram-v2
    [*] --> PENDING: a consumer asks, the AI report is copied
    PENDING --> ASSIGNED: at once, to the clinician with the fewest open requests
    ASSIGNED --> ASSIGNED: an admin gives it to another one
    ASSIGNED --> IN_REVIEW: started, or a draft saved
    IN_REVIEW --> ASSIGNED: given to another one, the draft is deleted
    IN_REVIEW --> RESPONSE_SENT: the answer is sent
    RESPONSE_SENT --> CLOSED: read by the consumer, or closed by an admin
    PENDING --> CLOSED: closed by an admin
```

A guest who asks is led to the registration first. The website remembers the check and its pass in the browser tab, sends the
request after signing in, and the check then belongs to the new account. Every step sends a notification.

No admin stands in between. A request is `PENDING` only while no clinician is available. It is handed out when one is approved or switched
on, and at every start of the API. The open requests of a clinician who is switched off go to somebody else.

## Tables

There are 26. Foreign keys stop anything that is still in use from being deleted.

```mermaid
erDiagram
    users |o--o{ verifications : "uploads, or nobody's account"
    users |o--o{ flagged_reports : "sends or reviews"
    users |o--o{ audit_events : "did"
    manufacturers ||--o{ medicines : "makes"
    medicines ||--o{ medicine_batches : "has"
    medicine_batches |o--o{ verifications : "was matched by"
    verifications ||--|| verification_details : "has"
    verification_details ||--o{ verification_findings : "issues and evidence"
    verifications ||--o{ flagged_reports : "is reported in"
    verifications ||--o| expert_review_requests : "is sent as"
    users ||--o{ expert_review_requests : "asks or answers"
    expert_review_requests ||--o| expert_review_responses : "gets"
    expert_review_requests ||--o{ expert_review_activity : "history"
    users ||--o{ notifications : "gets"
    data_sources ||--o{ data_sync_logs : "was imported in"
    data_sources ||--o{ medicine_price_records : "says"
    data_sources ||--o{ medicine_information : "says"
    data_sources ||--o{ medicine_country_status : "says"
    data_sources ||--o{ medicine_availability_records : "says"
    active_ingredients ||--o{ medicine_ingredients : "is in"
    medicines ||--o{ medicine_ingredients : "contains"
    active_ingredients |o--o{ medicine_information : "is described in"
    medicine_information ||--o{ medicine_interactions : "warns of"
    medicines |o--o{ medicine_price_records : "costs"
    verifications ||--o{ price_comparison_history : "was compared"
    medicines ||--o{ medicine_qr_codes : "carries"
    medicine_qr_codes |o--o{ qr_scan_history : "was scanned"
    medicines ||--o| rare_disease_medicines : "is listed in"
    medicines ||--o{ medicine_country_status : "approval, orphan status, marketing"
    medicines ||--o{ medicine_availability_records : "distribution, stock"
    medicines ||--o{ medicine_clinical_trials : "is studied in"
    data_sources ||--o{ medicine_clinical_trials : "says"
```

A check by somebody without an account has no user, only the role `CONSUMER`. The answer to that check holds a signed
pass, and the pass opens this one check for a day.

The full definition is in [database/schema.sql](../database/schema.sql). Alembic keeps its version number in a
separate database, `mediguard_meta`.

## Code

| Folder | What is in it |
|---|---|
| `backend/app/routes` | One file per area of the API. Each route names the roles that may use it |
| `backend/app/services` | The steps above, one file per step, usable and testable on their own |
| `backend/app/auth` | Passwords, tokens and role checks |
| `backend/app/models` | The tables as Python classes |
| `backend/app/storage`, `backend/app/notifications` | Private photos, and messages to users |
| `backend/training` | Training scripts and the Colab notebook |
| `datasets` | Downloading and preparing the training photos |
| `frontend/src/pages` | One file per page of the website |
| `scripts` | Setup, the one-click start, sample photos, measurements and the acceptance run |
