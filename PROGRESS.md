# Progress

Last updated: 2026-12-19. **Next: Phase 3.**

| Phase | State |
|---|---|
| 0 Scaffold | Done |
| 1 Database, accounts, roles | Done |
| 2 Upload, storage, quality checks | Done |
| 3 AI wrappers: detection, OCR, classifier, matching | Not started |
| 4 Pipeline, decision policy, failure handling | Not started |
| 5 Reports, admin editing, statistics | Not started |
| 6 Frontend screens | Not started. Only the home page exists |
| 7 Datasets and training | Not started. **No model has been trained** |
| 8 Evaluation and docs | Not started |
| 9 Hardening and acceptance | Not started |

## How to run

```powershell
npm run setup
npm run dev
```

Website http://localhost:5173, API docs http://localhost:8010/docs. Details are in [README.md](README.md).

## API so far

| Route | Who |
|---|---|
| `GET /api/health` | Anyone |
| `POST /api/auth/register`, `POST /api/auth/login` | Anyone |
| `GET /api/auth/me` | Signed in |
| `POST /api/verifications` | Signed in |
| `GET /api/verifications/{id}`, `GET /api/verifications/{id}/image` | Owner, admin, and other staff if suspicious |
| `GET /api/admin/users` | Admin. Changing roles comes in Phase 5 |

## Last test run

2026-12-19, Windows 11, Python 3.12 locally and 3.11 in Docker:

- `npm test`: 122 passed
- `npm run test:mysql`: 6 passed on MySQL 8.4
- `npm run lint` and the website build: clean
- By hand on the running containers: sign-in for all four roles, uploads through the website's address, and a
  database stop and restart

## To resume

1. Phase 3 adds `detection.py`, `ocr.py`, `classifier.py` and `matching.py` in `backend/app/services/`, each
   tested on its own with fake models.
2. They plug into `run_verification` in `backend/app/services/verification.py`. Replace the
   `not_available` steps there.
3. `VerificationStatus` is always `UNABLE_TO_VERIFY` until the Phase 4 policy exists.
4. Not assigned to a phase in the plan, so easy to miss: `GET /api/verifications/history`. Do it in Phase 4.

Left for Phase 9 on purpose: rate limits on sign-in and upload, the deletion job for old photos, and a limit on
how many large photos are processed at once.

## Needed from Musammil

Nothing is blocking Phase 3. For Phase 7:

- `ROBOFLOW_API_KEY` in `.env`.
- The 63 sample images (`data/uploads/*.png` from the earlier project). They were not found on this computer.
  They would also let the image-quality limits be checked on real photos.
