# How MediGuard is built

## Parts

```mermaid
flowchart LR
    browser["Browser<br/>React website"]
    subgraph docker["Docker Compose"]
        nginx["frontend<br/>nginx: website files, passes /api on"]
        subgraph private["Private network, no way out to the internet"]
            api["backend<br/>FastAPI and the models"]
            db[("mysql<br/>MySQL 8.4, nine tables")]
            photos[["uploads volume<br/>private photos"]]
            migrate["migrate<br/>runs once per start:<br/>tables and sample data"]
        end
    end
    weights[["backend/model_weights<br/>read only"]]
    google["Google Gemini, openFDA, Wikipedia<br/>only with a key and KEEP_OFFLINE=false"]

    browser -- "port 5173" --> nginx
    nginx -- "/api" --> api
    api -- "account that cannot change tables" --> db
    api --> photos
    migrate -- "account that can change tables" --> db
    weights --> api
    api -. "optional" .-> google
```

`START-MEDIGUARD.bat` runs the same API and website without Docker. It uses one SQLite file instead of MySQL.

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

The visual score, Gemini and a QR code can only hold back `APPEARS_GENUINE`. None of them can make a package
`SUSPICIOUS` or genuine alone. A detail that was typed in and fits the record, where clear print does not, gives
`UNABLE_TO_VERIFY`.

When a model breaks or the database does not answer, nothing is saved and the website says that nothing was
verified and offers to try again.

## Tables

There are exactly nine. Foreign keys stop anything that is still in use from being deleted.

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
| `backend/training` | Training scripts and the Colab notebook |
| `datasets` | Downloading and preparing the training photos |
| `frontend/src/pages` | One file per page of the website |
| `scripts` | Setup, the start without Docker, sample photos, measurements and the acceptance run |
