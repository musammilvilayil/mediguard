# Progress

Last updated: 2026-12-20. **Next: the addendum, see docs/ADDENDUM_PLAN.md.**

| Phase | State |
|---|---|
| 0 Scaffold | Done |
| 1 Database, accounts, roles | Done |
| 2 Upload, storage, quality checks | Done |
| 3 Detection, text reading, classifier, matching | Done. Runs without trained weights and says so |
| 4 Pipeline, decision rules, failures | Done |
| 5 Reports, admin editing, statistics, export | Done |
| 6 Website | Done, with the redesign |
| 7 Datasets and training | Scripts, notebook and model card done. **No model has been trained** |
| 8 Evaluation and docs | Scripts and documents written. Final measurements come after the addendum |
| 9 Hardening and acceptance | Limits, deletion of old photos, private logs and security review done. Acceptance run comes after the addendum |

## How to run

```powershell
npm run setup
npm run dev
```

Website http://localhost:5173, API docs http://localhost:8010/docs. Details are in [README.md](README.md).

## Last test run

2026-12-20, Windows 11, Python 3.12 locally and 3.11 in Docker:

- `npm test`: 304 passed
- Website build: clean
- In a real browser: 54 page views (every page, every role, phone and desktop) for layout, script errors and
  WCAG rules, and 17 actions such as signing up, uploading, reporting and editing records

## Datasets and training

- `ROBOFLOW_API_KEY` is empty, so 12 of the 13 sources were skipped. `npm run datasets -- download` prints the
  address of each one for downloading by hand. The Italian set (Apache-2.0) is
  downloaded: 718 files, of which 713 are usable and 5 are web pages saved as `.jpg`.
- The whole path from raw photos to weights that the app loads is tested with made-up photos.
- To train: follow [backend/training/colab.ipynb](backend/training/colab.ipynb). It ends with the command that
  brings the weights back.

## To resume

Phase 8 measures what exists: text reading, matching, the decision rules, speed and memory.

## Needed from Musammil

- `ROBOFLOW_API_KEY` in `.env`, for the package and authenticity photos.
- The 63 sample images (`data/uploads/*.png` from the earlier project) with their true name, batch number and
  dates. They were not found on this computer.
- A run on Colab or another computer with a graphics card. This one has none.
