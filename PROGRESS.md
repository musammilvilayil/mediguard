# Progress

Last updated: 2026-12-22. Everything from the first instructions and the [addendum](docs/ADDENDUM_PLAN.md) is built.
**No model has been trained**, because there is no Roboflow key and no graphics card.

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
| 9 Hardening and acceptance | Limits, deletion of old photos, private logs and security review done. `npm run accept` is written but was not run |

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

**2026-12-22:** eight photos of real packages were added to `samples/real` and to the check page, with their authors and licenses.
To read them, the app now looks for stamped print on its side, knows German labels, accepts batch numbers in two parts and
measures letters on slanted lines. A file that is not a photo made the server fail once the package finder was loaded. It now gets
the proper message.

## How to run

Double-click `START-MEDIGUARD.bat`, or with Docker:

```powershell
npm run setup
npm run dev
```

Website http://localhost:5173, API docs http://localhost:8010/docs. Details are in [README.md](README.md).

## What was tested

**The workflow, 2026-12-22, in Chrome against a separate copy with its own database: 33 of 33 steps passed**, without script
errors.

- *Visitor without an account, on a phone:* photo, filled-in form, "Appears genuine", another photo, "Suspicious", review
  request, reload, closed to other browsers, a corrected date, a blurry photo, wrong files, a lost connection.
- *Eight real packages, picked on the check page:* all eight answers as listed in [samples/real](samples/real/README.md). Batch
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

- `npm run accept`, which was extended for the addendum and has never run in this form
- `npm run evaluate`, since the reading of stamped print was changed. The numbers in [docs/EVALUATION.md](docs/EVALUATION.md) are from
  before. The extra looks only happen when batch or date are missing after the first one. On 18 soft photos of drawn boxes they
  changed no answer.
- `npm run evaluate -- speed`. In the browser test, on a busy computer, reading a real photo took 10 to 43 seconds.

## Datasets and training

- `ROBOFLOW_API_KEY` is empty, so 12 of the 13 sources were skipped. `npm run datasets -- download` prints the
  address of each one for downloading by hand. The Italian set (Apache-2.0) is
  downloaded: 718 files, of which 713 are usable and 5 are web pages saved as `.jpg`.
- The whole path from raw photos to weights that the app loads is tested with made-up photos.
- To train: follow [backend/training/colab.ipynb](backend/training/colab.ipynb). It ends with the command that
  brings the weights back.

## To resume

Run what is listed above under "Not run", then train the models.

## Needed from Musammil

- `ROBOFLOW_API_KEY` in `.env`, for the package and authenticity photos.
- The 63 sample images (`data/uploads/*.png` from the earlier project) with their true name, batch number and
  dates. They were not found on this computer.
- A run on Colab or another computer with a graphics card. This one has none.
- If wanted: `GEMINI_API_KEY`, for the second opinion.
