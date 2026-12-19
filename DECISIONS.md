# Decisions

Choices made while building, and why. Newest phase last.

## Phase 0: scaffold

- **Own ports: website 5173, API 8010, MySQL 3307.** The usual 8000 and 3306 were already used by other
  projects on the development computer. All three can be changed in `.env`.
- **npm scripts instead of only a Makefile.** `make` is not installed on Windows. The `Makefile` calls the
  same npm scripts, so both work.
- **Python packages go in `~/.mediguard/venv`, outside the project.** The project folder is synced by
  OneDrive, which is slow with thousands of small files. Set `MEDIGUARD_VENV` to use another place.
- **Python 3.11 in Docker, 3.11 or newer for local work.** The development computer has 3.12. NumPy is held at
  2.4 because 2.5 dropped Python 3.11.
- **OpenCV 4, not 5.** The detection and text-reading packages needed in Phase 3 are built around OpenCV 4.
- **`react-router` 8 instead of `react-router-dom`.** Version 8 removed the `-dom` package.
- **Recharts is not installed yet.** Nothing uses it before the Phase 6 charts.
- **The website and API share one address.** nginx (Docker) and Vite (development) pass `/api` to the API, so
  the browser never needs cross-origin access. CORS still allows only `FRONTEND_ORIGIN`.

## Phase 1: database, accounts, roles

- **MySQL 8.4**, the long-term support release of MySQL 8.
- **Alembic's version table is in a second database, `mediguard_meta`.** Otherwise `mediguard_db` would have
  seven tables, and the specification says exactly six.
- **Three MySQL accounts.** Root is only for set-up. `mediguard_migrator` may change tables and is used by the
  one-off `migrate` step. `mediguard_app`, used by the API, can only read and write rows.
- **Roles are checked against the database on every request**, not against the role inside the token. A role
  change therefore applies at once, not when the token expires.
- **The admin role check is on the whole admin router**, and a test calls every `/api/admin` route as a
  consumer. A new admin route cannot miss the check unnoticed.
- **Sending `role` when registering is refused with an error**, instead of being ignored.
- **Passwords: 10 to 128 characters, no composition rules.** Length matters more than symbols.
- **Error replies never repeat what was sent.** FastAPI's default validation errors include the submitted
  values, which would put passwords in responses.
- **Sample brands are invented** (`Samplomol`, `Demoxil`, ...) with manufacturers starting `SAMPLE`. Made-up
  batches under real brand names could be mistaken for facts about real medicines.
- **Demo passwords are only in README.md.** The seed script holds their hashes, and a test checks that the two
  agree. Demo accounts are never created when `APP_ENV=production`.

## Phase 2: uploads, storage, quality checks

- **An upload is saved as `UNABLE_TO_VERIFY` until Phase 4.** Nothing compares the package yet, so any other
  status would be false. The response lists each missing step as `not_available`.
- **The stored photo is a new file made from the pixels.** GPS position, other metadata and anything hidden
  after the image are dropped. JPEG is saved again at quality 95 without colour reduction.
- **Photos are shrunk to 4096 pixels on the longer side**, more than a 12-megapixel phone photo. This
  limits memory use.
- **File type is decided from the content.** The file name and declared type are ignored. Files with
  several pictures, which some phones save as `.jpg`, are accepted.
- **Oversized requests are refused before their body is read**, and requests that do not state a size are
  refused too.
- **Sharpness is a contrast-corrected Laplacian variance.** The plain version refused sharp photos taken in
  dim light. See [docs/QUALITY_THRESHOLDS.md](docs/QUALITY_THRESHOLDS.md).
- **Glare is a warning, not a refusal.** The batch number may still be readable, and Phase 3 will show
  whether it is.
- **Who can open a check and its photo:** the owner, any admin, and pharmacists and healthcare professionals
  when the result is `SUSPICIOUS`. Everyone else gets the same "not found" as for an id that does not exist.
- **All four roles can upload**, so an admin can demonstrate the system too.
- **`ai_analysis` holds JSON** with a version number: the explanation, the outcome of each step and the
  quality figures. The six tables have no other column for them.
