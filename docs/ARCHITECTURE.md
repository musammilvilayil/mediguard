# How MediGuard is built

## Parts

```mermaid
flowchart LR
    browser["Browser<br/>React website"]
    subgraph docker["Docker Compose"]
        nginx["frontend<br/>nginx: website files, passes /api on"]
        subgraph private["Private network, no way out to the internet"]
            api["backend<br/>FastAPI and the models"]
            db[("mysql<br/>MySQL 8.4, six tables")]
            photos[["uploads volume<br/>private photos"]]
            migrate["migrate<br/>runs once per start:<br/>tables and sample data"]
        end
    end
    weights[["backend/model_weights<br/>read only"]]

    browser -- "port 5173" --> nginx
    nginx -- "/api" --> api
    api -- "account that cannot change tables" --> db
    api --> photos
    migrate -- "account that can change tables" --> db
    weights --> api
```

## What happens to a photo

```mermaid
flowchart TD
    upload["Upload<br/>JPEG or PNG, up to 10 MB"] --> safe["Make it safe<br/>check the content, remove location data,<br/>turn upright, save again as a new file"]
    safe --> quality{"Clear enough?"}
    quality -- no --> unable["UNABLE_TO_VERIFY<br/>with a tip for a better photo"]
    quality -- yes --> detect["Find the package<br/>trained YOLOv8n, else the general model,<br/>else where the print is"]
    detect --> read["Read the print<br/>name, batch number, dates"]
    read --> look["Visual model<br/>skipped and said so when not trained"]
    look --> match["Compare with the records"]
    match --> rules{"Decision rules"}
    rules -- "name or batch number unreadable" --> unable
    rules -- "batch number or a date differs from the record" --> suspicious["SUSPICIOUS"]
    rules -- "name, batch number and expiry date match,<br/>and nothing else speaks against it" --> genuine["APPEARS_GENUINE"]
    rules -- "anything else, such as no record" --> unable
```

The visual score can only hold back `APPEARS_GENUINE`. It can never make a package `SUSPICIOUS`.

When a model breaks or the database does not answer, nothing is saved and the website says that nothing was
verified and offers to try again.

## Tables

There are exactly six. Foreign keys stop anything that is still in use from being deleted.

```mermaid
erDiagram
    users ||--o{ verifications : "uploads"
    users ||--o{ flagged_reports : "sends or reviews"
    medicines ||--o{ medicine_batches : "has"
    medicine_batches |o--o{ verifications : "was matched by"
    verifications ||--|| verification_details : "has"
    verifications ||--o{ flagged_reports : "is reported in"
```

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
| `scripts` | Setup, sample photos and measurements |
