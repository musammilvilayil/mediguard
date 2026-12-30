# Plan for the addendum (X0 to X10)

Written on 2026-12-20, before the code was changed. Where the addendum and the first instructions differ, the
addendum wins. Choices it leaves open are explained in [DECISIONS.md](DECISIONS.md).

## X0 Overrides

| | |
|---|---|
| **Exists** | Six tables with Alembic. `DATABASE_URL` already switches to SQLite for tests. Everybody must sign in to check |
| **Change** | Nine tables. `verifications.user_id` may be empty, and `actor_role` says who checked. Tests that expected six tables or a sign-in. The limits also count visitors by address |
| **Add** | Checks and reports without an account. A signed pass, valid for 24 hours, lets an anonymous visitor open only their own check. `START-MEDIGUARD.bat`, which runs everything without Docker on SQLite |

## X1 Tables

| | |
|---|---|
| **Exists** | Manufacturer as text in `medicines`. Issues and evidence inside a JSON column. Activity put together from other tables |
| **Change** | `medicines.manufacturer` becomes `manufacturer_id`, filled from the existing text. The API still shows the name |
| **Add** | `manufacturers`, `verification_findings`, `audit_events`, `GET /api/activity`. Also `users.is_active`, `flagged_reports.reporter_role`, the professional notes, and the details in X3, X4 and X7 |

## X2 Image quality

| | |
|---|---|
| **Exists** | Checks for size, sharpness, light, contrast and glare, with tips. They refuse a photo below any limit |
| **Change** | The measures, limits and penalties of the addendum, with a score from 0 to 100. Only a photo under 120 pixels or with almost no contrast is refused. Others are read, and their problems are listed |
| **Add** | Package coverage |

## X3 Reading the details

| | |
|---|---|
| **Exists** | RapidOCR, labels for batch and dates, most date styles, names by print height, positions on the photo |
| **Change** | Batch numbers of 4 to 20 characters, never a strength such as `500MG`. Swapped day and month. The first 30 lines are kept |
| **Add** | Values without a label, composition, manufacturer, explicit name labels, name scoring, enlarging small photos, mean confidence, a clear message when no text reader is installed |

## X4 QR codes

| | |
|---|---|
| **Exists** | Nothing |
| **Add** | Decoding with OpenCV, batch from the code when the print has none, an issue when the two differ |

## X5 Spelling and tampering

| | |
|---|---|
| **Exists** | Fuzzy name matching, conflicts with the record, a warning for expired batches |
| **Change** | Each of these becomes a finding |
| **Add** | Possible misspelling, comparison of the manufacturer, expiry before manufacture, missing details, the weak note about company names |

## X6 Gemini and web lookup

| | |
|---|---|
| **Exists** | Nothing. The API container has no way to the internet |
| **Add** | Both, switched off without `GEMINI_API_KEY`. A setting that opens the container to the internet, off by default. The website says when a photo would be sent to Google |

## X7 Photo first, then a form

| | |
|---|---|
| **Exists** | Choosing a photo, its preview, live steps |
| **Change** | The check page gets a second step: the form, filled from the photo |
| **Add** | `POST /api/verifications/preview`, which saves nothing. Edited details, stored with what the photo said |

## X8 Results and dashboards

| | |
|---|---|
| **Exists** | Status, explanation, comparison with the record, reports, statistics, role changes, medicines and batches |
| **Change** | The result page gets confidence, recommendation, issues, evidence, quality, versions and the outside reference |
| **Add** | Professional notes, changing your own name, staff accounts, switching accounts off, manufacturers, activity page |

## X9 Landing page and demo

| | |
|---|---|
| **Exists** | Landing page, About page, 16 sample medicines, 42 batches, four sample photos |
| **Change** | Landing page with the four steps and a check without an account. About page with scope and technology |
| **Add** | Demo buttons on the sign-in page, a `datasets/medicine_images/` folder with pictures for every outcome |

## X10 Tests

New tests for everything above, each with made-up text lines instead of a model. Old tests stay. Only those that
expected six tables or a required sign-in change, and each says why.

## Order

Database, reading and rules, Gemini, API, website, samples and the `.bat` file, tests, then Phases 7 to 9 again:
measurements, documents, security review and the new acceptance checklist.
