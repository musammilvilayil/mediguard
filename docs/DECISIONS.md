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
  dim light. See [docs/QUALITY_THRESHOLDS.md](QUALITY_THRESHOLDS.md).
  *Changed by the addendum: it asks for the plain variance and a score.*
- **Glare is a warning, not a refusal.** The batch number may still be readable, and Phase 3 will show
  whether it is.
- **Who can open a check and its photo:** the owner, any admin, and pharmacists and healthcare professionals
  when the result is `SUSPICIOUS`. Everyone else gets the same "not found" as for an id that does not exist. *Changed on
  2026-12-29: professionals see assigned expert reviews only, and there are no pharmacist accounts any more.*
- **All roles can upload**, so an admin can demonstrate the system too.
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

- **The design is a game: spot the difference** (since 2026-12-29, before that a strip of tablets). It is what the app does:
  it puts a package next to its record and shows what differs. **Apricot is the package in your hand, always on the left. Sky
  blue is its record, always on the right.** Pages about a package have an apricot head, pages about records a blue one, and
  pages where the two meet are split. What differs is set white on ink.
- **The home page opens with two boxes and one changed detail.** The visitor finds it by pressing it, or presses "Show me".
  The boxes are drawn in CSS (`PackBox.jsx`), so no picture and no 3D code is loaded. The medicines are made up. The app was
  given each of the three changed boxes and called it suspicious. It misread the name on the first, which was corrected by
  hand on the form before the comparison. The changed detail is never the batch number: the app finds
  the record by it, so with a wrong one there is nothing to compare and the answer is "Unable to verify".
- **The three result colours are used for results only**, always with an icon and words.
- **Gabarito**, round and heavy like the names on medicine boxes, is for headings. **Atkinson Hyperlegible**, made for people with low vision, keeps 0 and O or 1 and l apart. That matters when
  comparing batch numbers. The fixed-width cut is used for print next to its record.
- **Each role has its own start page**: its reviews for consumers, the assigned requests for healthcare professionals, and what
  is waiting for admins.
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
  that could be read without mistakes. See [docs/QUALITY_THRESHOLDS.md](QUALITY_THRESHOLDS.md).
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
- **A QR code can speak against a package, never for it.** Since 2026-12-29 a code that names another batch than the print
  makes the package `SUSPICIOUS`, if the record confirms the print, the photo is sharp and nothing was corrected against it. Codes are read at double size: of 24 drawn photos, the reader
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
  [docs/QUALITY_THRESHOLDS.md](QUALITY_THRESHOLDS.md).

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
  listed in [datasets/medicine_images/real](../datasets/medicine_images/real/README.md) and below the photos on the check page.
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
- **The fifty photos in [tests/real_photos](../tests/real_photos/README.md) are tests, not a measurement.** The rules were improved with
  the same photos, so the result says nothing about how often other photos are read correctly.
- **To show "Suspicious" with a real package, the record is changed and never the print.** The ending of the reference code says
  what is different. The QR codes that name another batch were added beside the boxes and say so in the photo.
- **All records for photos are in `database/seed_photo_tests.csv`**, and each one names its photo.
- **A batch number with three digits needs a label and a colon.** "LOT:053" is one, "LOT 100 TABLETS" is not. "LOT1053" can be
  "LOT:053" with a misread colon, so it is only a guess when something clearer is on the package.
- **A number without a label counts only next to the dates**, in print of the same size, and stays a guess. A guess can confirm a
  record but never contradict it.
- **"1/26" against "11/26" in the record is not a conflict.** On a real box one digit was not read, and the app called a correct package
  suspicious.
- **A misread stamp stays "Unable to verify".** The batch number of the purple stamp on the Neorelax strip is not read at any
  size that was tried. It is in the samples so that this limit can be seen.

## Medicine information platform (2026-12-29)

The full instructions are in [PLATFORM_SPEC.md](PLATFORM_SPEC.md).

### Roles and accounts

- **There are three roles.** Old pharmacist accounts became approved healthcare professionals with the designation "Pharmacist",
  because an admin had added each of them. They now see assigned cases only.
- **A professional can register alone, and gets nothing until an admin approves the account.** Until then only the public parts work.
- **The website calls this role "Clinician"** (2026-12-30). Its name in the database and the API stays `HEALTHCARE_PROFESSIONAL`.
- **There is one demonstration clinician** (2026-12-30). "Demo Reviewer" was removed. In older databases that account is switched off, and
  its open requests go to a clinician.
- **A review request goes straight to a clinician** (2026-12-30), the one with the fewest open requests. The first version wanted an admin
  to choose. An admin can still give it to another clinician.
- **Professionals no longer see all suspicious checks, notes and statistics.** The specification gives them assigned cases only. Admins
  keep these parts.

### Records and sources

- **The official data are loaded in every installation, the invented ones only with `SEED_DEMO_DATA`.** Each file is loaded once. What an
  admin changes afterwards stays.
- **The catalogue does not change the result of a verification.** A product in the list proves nothing about a package. It is only
  used to know which prices to compare.
- **Whole lists without an open license are not included**, see [DATASETS.md](../datasets/DATASETS.md#medicine-data).
- **A record from an invented source stays invented.** Such a source cannot be turned into a real one, and its records are never listed as
  "not checked for a long time".

### Prices

- **MRP and government ceiling price are never in one comparison.** The ceiling price stands in its own box and says what it is.
- **Without a full formulation nothing is compared.** Only one exception exists: one known ingredient, strength and form are printed,
  and no word on the package points to a special release.
- **At most ten products are shown**, spread from the cheapest to the dearest, with the scanned one marked.
- **The savings are for one pack like the scanned one**, at the lowest unit price.
- **Prices are also shown for a medicine from the search** (2026-12-30), and for everybody. The specification had them only after a
  verification.
- **"Suggested" means the two lowest listed prices** of exactly the same formulation, never "better". The records say nothing about quality.
  When the chosen one is already the cheapest, the next two are shown with what they cost more. For a real medicine an invented product is
  never suggested, so some have one suggestion or none.

### QR scanner

- **An unknown batch or serial number gives "Unregistered code", a different value "Information mismatch".** Neither calls a medicine
  counterfeit.
- **The browser reads the camera with zxing-wasm**, the same library as the API. The usual jsQR cannot read Data Matrix, the kind that medicine
  packages carry.
- **Doubtful scans wait for an admin.** Text that is not about a medicine is shown but not stored.

### Expert reviews

- **One request for each verification**, and only for a suspicious one.
- **The AI report is copied into the request.** So the professional and the consumer see what the software said that day, also when photos
  and records change later.
- **Opening a request does not start it.** The professional starts it, or saves a draft.
- **Reassigning deletes the draft**, because it was one person's unfinished opinion.
- **The name of the professional is shown with the answer only.**
- **Photos of reviewed packages are not deleted after 90 days.** The answer could not be understood without them.

### Website

- **The folders of the project were kept**, instead of the names in section 16 of the instructions. The parts are the same, and
  renaming everything would only have hidden the real changes.
- **The verification ID `MGV-000012` is the number of the check**, written longer. It needs no column of its own.
- **The admin pages are a separate file that only admins load.**
- **Wide tables turn into cards on a phone.**

### An answer for every photo (2026-12-29)

- **The three answers stay, and each now says what was found.** Of 58 real photos, 30 said "Unable to verify" for very
  different reasons: a blurry photo, a side without a batch number, a batch that nobody recorded, a paper cup. The first line
  of a result tells these apart and names the next step. It is made from the stored analysis, so older results have it too.
- **No answer was made friendlier.** A package without a readable batch number or without a record still cannot be verified.
- **Active ingredients are looked for in the print**, with accents and French endings removed. From nine letters on, one
  misread letter is allowed. They only explain what the medicine is for, with the source.
- **Two sample strips got the record of their batch, and seven packages a record of the medicine without a batch.** They are
  test data, marked `SAMPLE`.
- **An emptied field counts.** Somebody who deletes a misread batch number in the form gets an answer without it. Until 2026-12-29
  the misread number was used again, because FastAPI reports an empty form field as missing.
- **The batch number may come from a second photo.** It is read, fills only empty fields and is not stored. What it filled in
  counts as typed by hand.
- **`npm run accept` builds from a copy in `~/.mediguard`.** Docker refuses files that OneDrive has synced.
