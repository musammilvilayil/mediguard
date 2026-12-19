# MediGuard

MediGuard screens a photo of a medicine package. It is designed to read the name, batch number and
dates on the package, compare them with reference records, and answer `APPEARS_GENUINE`, `SUSPICIOUS`
or `UNABLE_TO_VERIFY`.

> **Preliminary screening only.** MediGuard cannot confirm that a medicine is genuine or counterfeit.
> Ask a pharmacist, the manufacturer or your medicines regulator, and do not change your medication
> because of a result.

## What works today

Phases 0 to 2 of 9 are built. [PROGRESS.md](PROGRESS.md) has the full list.

| Works | Not built yet |
|---|---|
| Accounts, sign-in and the four roles | Package detection, text reading, visual analysis (Phase 3) |
| Photo upload, private storage, image-quality checks | Matching against records and real results (Phase 4) |
| Database with sample medicines and batches | Reports, admin editing, statistics (Phase 5) |
| API docs page, home page | Upload, history and dashboard screens (Phase 6) |

Until Phase 4, every upload is answered `UNABLE_TO_VERIFY`, with the reason. No model has been trained.

## Run it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/), Node 22.12 or newer, and
Python 3.11 or newer.

```powershell
npm run setup
npm run dev
```

`npm run setup` creates `.env` with random secrets and installs the packages. `npm run dev` starts
MySQL, the API and the website, creates the tables and loads the sample data.

| Address | What it is |
|---|---|
| http://localhost:5173 | Website |
| http://localhost:8010/docs | API docs, where you can try every route |
| `127.0.0.1:3307` | MySQL |

If a port is in use, change `FRONTEND_PORT`, `BACKEND_PORT` or `MYSQL_PORT` in `.env`. When you change
`FRONTEND_PORT`, change `FRONTEND_ORIGIN` to match.

`docker compose down` stops everything and keeps the data. `docker compose down -v` also deletes the
database and every uploaded photo.

## Demo accounts

These passwords are public. The accounts are created only when `APP_ENV` is not `production` and
`SEED_DEMO_DATA` is `true`.

| Role | Email | Password |
|---|---|---|
| Consumer | `consumer@mediguard.example` | `Consumer-Demo-2026` |
| Pharmacist | `pharmacist@mediguard.example` | `Pharmacist-Demo-2026` |
| Healthcare professional | `clinician@mediguard.example` | `Clinician-Demo-2026` |
| Admin | `admin@mediguard.example` | `Admin-Demo-2026` |

Registering always creates a consumer account.

The sample medicines and batches are invented and labelled `SAMPLE`. Never use them to judge a real
medicine.

## Try an upload

1. Open http://localhost:8010/docs and run `POST /api/auth/login` with a demo account.
2. Copy `access_token`, choose **Authorize**, and paste it.
3. Run `POST /api/verifications` with a JPEG or PNG photo, up to 10 MB.

## Tests

```powershell
npm test
npm run test:mysql
npm run lint
```

`npm test` needs neither Docker nor a GPU. `npm run test:mysql` checks the schema, migration and account
permissions on real MySQL, so start it first with `docker compose up -d mysql`. It works in temporary
databases and leaves your data alone.

With `make` installed, `make dev`, `make test` and the rest do the same.

## Settings

Every setting is an environment variable, listed with its default in [.env.example](.env.example).
The image-quality thresholds are explained in [docs/QUALITY_THRESHOLDS.md](docs/QUALITY_THRESHOLDS.md).

## Work on the code without rebuilding containers

```powershell
docker compose up -d mysql migrate
npm run dev:backend
npm run dev:frontend
```

Run the last two in separate terminals. Uploads then go to `backend/storage/uploads`. If this folder is
synced by OneDrive or similar, set `STORAGE_DIR` in `.env` to a folder outside it, so that private photos
are not copied to the cloud.

## Layout

```
backend/app/        API: auth, routes, services, database
backend/alembic/    Table creation and changes
database/           schema.sql, sample data, MySQL first-run script
frontend/           React website
tests/              Automated tests
docs/               Notes and measurements
```

Decisions and the reasons for them are in [DECISIONS.md](DECISIONS.md).

## Known limits

- It cannot test what a medicine contains. Only a laboratory can.
- Reference data may be incomplete, so a missing record never means a medicine is counterfeit.
- The quality thresholds were set on computer-drawn test images, not real photos.
