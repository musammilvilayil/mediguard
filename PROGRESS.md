# Progress

Last updated: 2026-12-20. **Next: Phase 7.**

| Phase | State |
|---|---|
| 0 Scaffold | Done |
| 1 Database, accounts, roles | Done |
| 2 Upload, storage, quality checks | Done |
| 3 Detection, text reading, classifier, matching | Done. Runs without trained weights and says so |
| 4 Pipeline, decision rules, failures | Done |
| 5 Reports, admin editing, statistics, export | Done |
| 6 Website | Done, with the redesign |
| 7 Datasets and training | In progress. **No model has been trained** |
| 8 Evaluation and docs | Not started |
| 9 Hardening and acceptance | Not started |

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

## To resume

Phase 7 starts with `datasets/download.py`. `npm run train` still says that the phase is not built.

## Needed from Musammil

- `ROBOFLOW_API_KEY` in `.env`, for the package and authenticity photos.
- The 63 sample images (`data/uploads/*.png` from the earlier project) with their true name, batch number and
  dates. They were not found on this computer.
- A run on Colab or another computer with a graphics card. This one has none.
