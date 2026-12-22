# Decisions

Choices made while building, and why. Newest last. The [addendum](#addendum) changed some earlier ones, and those are
marked.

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
  one table more than the specification allows.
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
  *Changed by the addendum: it asks for the plain variance and a score.*
- **Glare is a warning, not a refusal.** The batch number may still be readable, and Phase 3 will show
  whether it is.
- **Who can open a check and its photo:** the owner, any admin, and pharmacists and healthcare professionals
  when the result is `SUSPICIOUS`. Everyone else gets the same "not found" as for an id that does not exist.
- **All four roles can upload**, so an admin can demonstrate the system too.
- **`ai_analysis` holds JSON** with a version number: the explanation, the outcome of each step and the
  quality figures. *Since the addendum, issues and evidence have their own table.*

## Phase 3: reading the package

- **Three levels of package detection**: weights trained for this project, the public YOLOv8n, then simple
  print detection. Only trained weights may say "there is no package". The other two cannot know, so the whole
  photo is read.
- **RapidOCR models are inside the installed package.** Reading needs no internet. EasyOCR and Tesseract can be
  chosen with `OCR_ENGINE`.
- **Dates are read day first, and a month alone means its last day** (`EXP 02/2028` is 29 Feb 2028).
- **The place of a detail inside a line is estimated from typical letter widths.** The text reader gives the
  corners of a whole line only. The marks on the photo are for people. No rule uses them.
- **A name is matched against every recorded name**, and generic words such as "tablets" are ignored.
- **Nothing read with confidence under 0.80 is used as evidence**, for or against a medicine.

## Phase 4: the decision

- **Required evidence is the name and the batch number.** `APPEARS_GENUINE` also needs the expiry date to equal
  the record.
- **A visual score can only hold back `APPEARS_GENUINE`.** It never makes a package `SUSPICIOUS` by itself.
- **No counterfeit is ever declared because something is missing**: an unreadable photo, an unknown batch or a
  missing record all give `UNABLE_TO_VERIFY`.
- **One photo is processed at a time.** Others wait up to 30 seconds and are then asked to try again. Two at once
  would double the memory and make both slower.
- **A failure saves nothing.** If the AI or the database fails, the API answers with a retryable error, so a
  failed check can never appear in the history as a result.
- **The API container has no way out to the internet.** One AI library sends usage statistics. That is switched
  off, and a private Docker network makes sure of it. The API is reached through the website's nginx.

## Phase 5: reports, records, statistics

- **Staff notes are reports too.** *Changed by the addendum: professional notes are their own column, and a staff member can
  still request a review.*
- **One open report per person and check.** A second one is refused until the first is answered.
- **An admin cannot change their own role**, so the last admin cannot lock everyone out by accident.
- **A medicine with batches, and a batch used by a check, cannot be deleted.** Old results must keep pointing at
  the record they were compared with.
- **The detailed analysis is sent only to healthcare professionals and admins**, not just hidden on the page.
- **Exports follow the same access rules as the list on screen**, and cells that a spreadsheet would run as a
  formula are made harmless.

## Phase 6: the website

- **One idea carries the design: a highlighter marks what the app has read.** Yellow means "read from the photo"
  and the main action. The three result colours are used for results only, always with an icon and words.
- **Atkinson Hyperlegible**, made for people with low vision, keeps 0 and O or 1 and l apart. That matters when
  comparing batch numbers. The fixed-width cut is used for print next to its record.
- **Each role has its own start page**: a camera for consumers, a list of work for pharmacists, patterns for
  healthcare professionals, waiting reports for admins.
- **The steps shown during a check are real.** The API reports the step it is on, and the page asks for it. The
  list is kept in memory, which is enough for one API process.
- **Page changes use the browser's own view transitions** through React. No animation library was added.
  Movement is switched off for people who ask their device for that.
- **The sign-in is kept in `sessionStorage`**, so closing the tab signs out. It is not safe against a script
  running in the page, so the page loads no outside scripts.
- **Sample photos are offered on the check page**, because only sample medicines are recorded. They are drawings
  made by `scripts/make_samples.py`.

## Phase 7: datasets and training

- **Datasets live in `~/.mediguard/datasets`**, because the project folder is synced by OneDrive.
- **The newest version of each Roboflow set is used, and its augmented copies are dropped.** The training scripts
  make their own changes, and a copy must never end up in the test set.
- **Photos are split by group.** A group is a capture session plus everything that looks nearly the same.
- **Weights replace the app's model only with `--install`.** An experiment cannot change the app by accident.
- **Photos are prepared for the network in the same way in training and in the app.** A test compares the two.
- **No mirrored photos for anything that reads print.** Mirrored print does not exist.
- **"No data" is written as empty, not as 0**, so a missing measurement cannot pass for a bad score.
- **The print detector is trained but not connected.** It should be added only if it measurably improves reading.

## Phase 8: measuring

- **The evaluation page is written by a script from saved results.** A number without a results file cannot appear
  on it, and a missing one shows as "Not trained" or "Not measured".
- **Whole checks are measured on drawn boxes**, because no set of real photos has known batch numbers and dates. The
  page says so at the top.
- **Every share has a 95% confidence interval**, so that 20 of 20 is not read as perfect.
- **The photo limits were loosened after measuring.** The first ones, set before text reading existed, refused photos
  that could be read without mistakes. See [docs/QUALITY_THRESHOLDS.md](docs/QUALITY_THRESHOLDS.md).
- **Sharpness is measured in four directions and the worst one counts.** A shaken photo keeps some edges sharp and got
  nearly the same score as a good one before.
- **Reading old app results as the truth was not done.** The text reader cannot be judged by its own earlier answers.

## Phase 9: protection

- **Limits are counted in memory**, because the app runs as one API process and no table is meant for them.
- **Wrong passwords are counted per email and address together**, so nobody can lock another person out by guessing
  wrong on purpose.
- **Old photos are deleted, results are kept.** After 90 days the photo, the text and the link to the batch go. The
  result, its date, its reports and which details differed stay, so the statistics remain correct.
- **A check with an open report is not cleared**, because the admin still needs the photo.
- **An empty `image_path` marks a cleared check.** The column may not be NULL, and a new column was not needed.
- **The API writes its own short log** instead of the server's, so that addresses, search words and error texts
  with private data never reach it.

## Addendum

Where it differs from the first instructions, the addendum wins.

### Tables and accounts

- **Tests that expected six tables, or a sign-in before a check, were changed on purpose.** Both were rules of the first
  instructions, and the addendum replaces them.
- **An anonymous check is opened with a signed pass**, not by its number. Numbers can be guessed. The pass is kept in the
  browser tab for 24 hours and opens nothing else.
- **Visitors without an account are limited by address**, 15 checks in 10 minutes. The address is held in memory only and
  is never saved.
- **Accounts are switched off, not deleted**, so that old checks and the activity log keep their owner.
- **Changing the password was added**, although nobody asked for it: an admin sets the first password of a staff account,
  so that person must be able to replace it.
- **The activity log holds numbers and record names only.** A failed sign-in for an unknown email is logged too, without the
  email. Otherwise the time to answer would show which emails exist.

### Reading and findings

- **A guess is weaker than print with a label.** A date or batch number that stands on the package without "EXP" or "BATCH"
  can support a match, but a difference in it is never a conflict. The same goes for what Gemini reads.
- **A blurry photo can neither accuse nor confirm.** A difference in it gives `UNABLE_TO_VERIFY`, and so does a match.
- **A name that is nearly right is suspicious only if** it was read very clearly, the letters are not ones that look alike,
  and the batch number belongs to that medicine. Otherwise it is listed as a possible misspelling, and the answer is
  `UNABLE_TO_VERIFY`.
- **An expired package that matches its record keeps its answer.** Whether it is expired and whether it is genuine are two
  questions. The result says first that it is expired.
- **An expiry date before the manufacturing date is suspicious without any record**, if both are printed with labels.
- **A QR code can hold back "Appears genuine", nothing more.** Codes are read at double size: of 24 drawn photos, the reader
  found the code in 6 at normal size and in 18 at double size.
- **The company-name note is only information.** Words like "Pharma" or "Labs" never count for or against a package.
- **The evidence number adds up what was read and compared**: name 25, batch 25, expiry 20, made 10, manufacturer 10, photo
  quality 10. It was not calibrated against real counterfeits, so the page says that it is not a probability.

### Corrections in the form

- **A correction cannot turn a suspicious package into a genuine one.** If clear print says one thing and the typed value
  another, and the typed one fits the record, the answer is `UNABLE_TO_VERIFY`.
- **A typed value that differs, where the print agrees with the record, counts as a typing error**, not as suspicious.
- **Dates are typed as they are printed**, such as `02/2028`, because that is what people see.
- **The second request sends the photo again.** The API remembers for ten minutes what it read in a file, so the photo is
  not read twice, and nobody has to trust a reading that comes back from the browser.

### Photo quality

- **The score follows the addendum exactly.** Only photos under 120 pixels or without contrast are refused. The plain
  Laplacian variance also falls in dim light. That costs points, but the print is still read. See
  [docs/QUALITY_THRESHOLDS.md](docs/QUALITY_THRESHOLDS.md).

### Gemini and the web

- **Gemini can only make a result stricter.** If all details come from Gemini, the answer cannot be `APPEARS_GENUINE`.
- **Gemini's spelling never replaces clear print.** Language models tend to write the usual spelling, which would hide a
  misspelled brand.
- **The API container stays offline unless `KEEP_OFFLINE=false`.** A key alone does not open it, so nobody sends photos out by
  accident.
- **The web lookup runs only with a key**, as a separate request after the result, and never changes it.

### Starting without Docker

- **`START-MEDIGUARD.bat` uses SQLite**, because MySQL would need its own installation. Its data is in
  `~/.mediguard/local`, outside the folder that OneDrive copies.
- **It builds the website and serves the finished files.** That loads faster than the development server, and the two can run
  at the same time. If a port is taken, it uses the next free one.

### Photos of real packages

- **The photos come from Wikimedia Commons**, because every file there names its license. Authors, licenses and changes are
  listed in [samples/real](samples/real/README.md) and below the photos on the check page.
- **Three photos have a record that was copied from the photo by eye**, with the reference code `SAMPLE-PHOTO-…`. Without a
  record every real package gets "Unable to verify", and the rest of the check could not be shown. One record has a wrong date
  on purpose. The records say nothing about the real products.
- **They are added to existing databases too**, but only while their manufacturer is missing. What an admin changes or deletes
  stays that way.
- **When batch or date is missing, the app looks again at a small copy (800 pixels), turned by a quarter and level.** Stamps on
  strips often run along the edge. Five sizes were tried on eight photos of seven packages. Turned, 800 pixels gave 11 correct
  details next to their labels, 1200 also 11, 1000 gave 10 and 1600 gave 9. Level, 1000 pixels gave 9 and 800 gave 7, but together
  with the turned look both complete the same five photos. 800 is the faster one. Eight photos are few, so this should be tested
  again with more.
- **The name is chosen by the height of the letters**, not of the box around the line, which is tall for any slanted line.
- **A label may be followed by a batch number in two parts**, such as `B.No. DF 8262`. Without a label that stays unread.
- **A misread stamp stays "Unable to verify".** The batch number of the purple stamp on the Neorelax strip is not read at any
  size that was tried. It is in the samples so that this limit can be seen.
