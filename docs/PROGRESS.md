# Progress

Last updated: 2026-12-30. The application was rebuilt as a medicine information platform, following
[PLATFORM_SPEC.md](PLATFORM_SPEC.md). What was built before for the first instructions and the [addendum](ADDENDUM_PLAN.md) is part of it.
**The models were trained on 2026-12-30** in Google Colab. The package detector is in use. The visual model and the print
detector are left out, because their results were not good enough. The [model card](../model_weights/MODEL_CARD.md) says why.

| Platform | State |
|---|---|
| Three roles, checks that move to a new account, 26 tables | Done. Existing databases are updated without losing anything |
| Medicine records with sources, CSV and Excel import | Done. The official data are a selection |
| Medicine Information Search, rare disease medicines | Done |
| Compare Medicine Prices, after a check and in the search, with two suggestions | Done |
| Medicine QR Scanner, camera and photo | Done |
| Expert review with messages, straight to a clinician | Done |
| Pages for consumers, clinicians and admins | Done |

**Changed on 2026-12-30:** the first page opens with a shelf of packages, and "Spot the difference" comes further down. The demo reviewer is
gone, and requests reach a clinician without an admin. Medicines from the search have a price comparison and two suggestions. The runs
below are from before these changes.

The two tables below are from the time before that.

| Phase | State |
|---|---|
| 0 Scaffold | Done |
| 1 Database, accounts, roles | Done |
| 2 Upload, storage, quality checks | Done |
| 3 Detection, text reading, classifier, matching | Done. Runs without trained weights and says so |
| 4 Pipeline, decision rules, failures | Done |
| 5 Reports, admin editing, statistics, export | Done |
| 6 Website | Done, with the redesign |
| 7 Datasets and training | Scripts, notebook and model card done. Nothing trained |
| 8 Evaluation and docs | Done, except the measurement of time and memory |
| 9 Hardening and acceptance | Limits, deletion of old photos, private logs and security review done. `npm run accept` passes |

| Addendum | State |
|---|---|
| X0 Nine tables, checks without an account, `START-MEDIGUARD.bat` | Done |
| X1 Manufacturers, findings, activity log | Done |
| X2 Photo quality score | Done |
| X3 Reading rules | Done |
| X4 QR codes | Done |
| X5 Spelling and tampering | Done |
| X6 Gemini and web lookup | Done, tested with recorded answers only. There is no key |
| X7 Form filled in from the photo | Done |
| X8 Result page, staff and admin pages | Done |
| X9 Landing page, demo sign-in, 16 medicines, 42 batches, 8 sample photos | Done |
| X10 Tests | Written, see below |

**2026-12-22:** eight photos of real packages were added to `datasets/medicine_images/real` and to the check page, with their authors and licenses.
To read them, the app now looks for stamped print on its side, knows German labels, accepts batch numbers in two parts and
measures letters on slanted lines. A file that is not a photo made the server fail once the package finder was loaded. It now gets
the proper message.

**2026-12-26:** fifty more real photos were added in [tests/real_photos](../tests/real_photos/README.md), five for each of ten cases, with
one test for every photo. To read them, the app now knows French labels and months, batch numbers with three digits, numbers that
stand above the dates without a label, and strengths such as "150/12,5 mg". A general word such as "Pharma" is no longer compared as a
company name, and a month that may have lost its first digit is no longer called a conflict.

**2026-12-29, after the platform:** every result now says in its first line what was found, and names the active ingredients. A second
photo can fill in the batch number. Before, 30 of 58 real photos gave the same general "Unable to verify". The website got its own
look, first a strip of tablets and then, on the same day, a game: spot the difference between a package and its record. Every page
follows it, with apricot for the package and blue for the record. Reasons are in [DECISIONS.md](DECISIONS.md).

## How to run

Double-click `START-MEDIGUARD.bat`, or with Docker:

```powershell
npm run setup
npm run dev
```

Website http://localhost:5173, API docs http://localhost:8010/docs. Details are in [README.md](../README.md).

## What was tested

**The platform in Chrome, 2026-12-29, against a separate copy with its own database.** All steps passed, and again after the new
design:

- *Guest, 16 steps:* verification, details, prices, a code read by the camera, five photos of codes, search with the keyboard, rare
  disease medicines.
- *Expert review, 12 steps:* a guest asks and registers, the request goes on by itself, an admin assigns and reassigns it, draft, answer,
  message, closing. Other accounts cannot open it.
- *Administration, 9 steps:* approving a professional, prices, codes, a file with one wrong row, scans, activity log, phone menu.
- All 20 admin pages at two widths, without script errors and without sideways scrolling.

In some long runs the test browser itself crashed. About 200 single page loads did not repeat it, so the cause is not known for sure.

**Acceptance run, 2026-12-29:** `npm run accept` passed all 28 points on an empty copy in Docker, see [ACCEPTANCE.md](ACCEPTANCE.md). The
first run found a mistake that is now corrected: a detail that was deleted in the form was taken from the photo again.

**Updating a database, 2026-12-29:** tried on a copy of the one in use here. All accounts, checks, batches and log entries were still
there afterwards. That database held 3 of the 36 records for real photos. The next start adds the others.

**Automatic tests, 2026-12-29:** 724 passed, and the 8 that need MySQL passed against the database of the acceptance copy.
`npm run check:samples` gave the expected answer for all 16 samples.

**Real photos, 2026-12-29:** all fifty gave the expected answer and the expected first line, and the active ingredient was
recognised on all packages that can be read. Of these and the eight in `samples/real`, 13 appear genuine, 21 are suspicious and 24 cannot
be verified: 5 blurry, 5 without a batch number on that side, 5 that are not medicines, 5 with a batch that is not in the records,
and 4 of `samples/real`. The records of most of these packages were copied from the photos, some with a mistake on purpose, so this
shows that the rules work and is not a measure of accuracy.

**Real photos, 2026-12-26:** `npm run test:photos` read the fifty photos in [tests/real_photos](../tests/real_photos/README.md) and gave the
expected answer for all of them, in ten minutes. The rules were improved with the same photos, so this is not a measure of accuracy.
Three photos were exchanged on the way: one was not blurry enough for its case, and two swapped their cases, because a batch number
without a label gives way to the one in a QR code.

One photo of every case was also uploaded in Chrome against a separate copy: all ten answers were right, without script errors. On the
Plavix box the app takes "Clopidogrel" for the name, because it does not read the lettering of the brand.

**Automatic tests, 2026-12-26:** 650 passed, and `npm run check:samples` gave the expected answer for all 16 older samples. The 8 tests that
need MySQL were not run again, because Docker was off.

**The workflow, 2026-12-22, in Chrome against a separate copy with its own database: 33 of 33 steps passed**, without script
errors.

- *Visitor without an account, on a phone:* photo, filled-in form, "Appears genuine", another photo, "Suspicious", review
  request, reload, closed to other browsers, a corrected date, a blurry photo, wrong files, a lost connection.
- *Eight real packages, picked on the check page:* all eight answers as listed in [datasets/medicine_images/real](../datasets/medicine_images/real/README.md). Batch
  number and expiry date were read correctly on the four where both are complete and legible to the app (Cetcip, chlordiazepoxide,
  oxycodon, Iverheal). The stamp on the Neorelax strip was not read, and of the torn Welset strip only the batch number.
- *New consumer:* register, sign in, check, history.
- *Pharmacist and healthcare professional:* list of suspicious checks, notes, CSV and PDF, statistics.
- *Admin:* answer the review (the visitor sees it, but not the professional note), add a manufacturer, medicine and batch, add a
  staff account and switch it off, activity log, sign out.

**Automatic tests, 2026-12-22:** all 620 passed, not all in one run. 611 passed in the complete run. One new test had a mistake and
was corrected, and the 8 tests that need MySQL were run on their own once Docker was started (`npm run test:mysql`). After that, one rule
for letters that look alike was changed, and only the tests of the comparison and the decision were run again.

**Sample photos, 2026-12-22:** `npm run check:samples` gave the expected answer for all 16.

**Not run:**

- `npm run evaluate`, since the reading of stamped print was changed. The numbers in [docs/EVALUATION.md](EVALUATION.md) are from
  before. The extra looks only happen when batch or date are missing after the first one. On 18 soft photos of drawn boxes they
  changed no answer.
- `npm run evaluate -- speed`. In the browser test, on a busy computer, reading a real photo took 10 to 43 seconds.

## Datasets and training

- `ROBOFLOW_API_KEY` is empty, so 12 of the 13 sources were skipped. `npm run datasets -- download` prints the
  address of each one for downloading by hand. The Italian set (Apache-2.0) is
  downloaded: 718 files, of which 713 are usable and 5 are web pages saved as `.jpg`.
- The whole path from raw photos to weights that the app loads is tested with made-up photos.
- To train: follow [backend/training/colab.ipynb](../backend/training/colab.ipynb). It ends with the command that
  brings the weights back.

## To resume

Run what is listed above under "Not run", then train the models.

## Needed from Musammil

- `ROBOFLOW_API_KEY` in `.env`, for the package and authenticity photos.
- The 63 sample images (`data/uploads/*.png` from the earlier project) with their true name, batch number and
  dates. They were not found on this computer.
- A run on Colab or another computer with a graphics card. This one has none.
- If wanted: `GEMINI_API_KEY`, for the second opinion.
