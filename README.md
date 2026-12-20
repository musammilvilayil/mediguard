# MediGuard

MediGuard checks a photo of a medicine package. It reads the name, batch number and dates, compares them with
reference records, and answers **Appears genuine**, **Suspicious** or **Unable to verify**, with the reasons.

> **Preliminary screening only.** MediGuard cannot confirm that a medicine is genuine or counterfeit.
> Ask a pharmacist, the manufacturer or your medicines regulator, and do not change your medication
> because of a result.

## Run it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/), [Node](https://nodejs.org) 22.12 or
newer, [Python](https://www.python.org/downloads/) 3.11 or 3.12, and about 10 GB of free disk space.

```powershell
npm run setup
npm run dev
```

`npm run setup` creates `.env` with random secrets and installs everything. It downloads a few GB the first time.
`npm run dev` starts MySQL, the API and the website, creates the tables and loads the sample data.

| Address | What it is |
|---|---|
| http://localhost:5173 | The website |
| http://localhost:8010/docs | The API, where you can try every route |
| `127.0.0.1:3307` | MySQL |

`docker compose down` stops everything and keeps the data. `docker compose down -v` also deletes the database and
every uploaded photo.

## Try it

Sign in with a demo account, open **Check**, and pick one of the sample photos on that page. One matches the
records, one has a wrong expiry date, one has a batch that is not in the records, and one is blurry.

| Role | Email | Password | Can also |
|---|---|---|---|
| Consumer | `consumer@mediguard.example` | `Consumer-Demo-2026` | |
| Pharmacist | `pharmacist@mediguard.example` | `Pharmacist-Demo-2026` | See all suspicious checks, add review notes, see statistics |
| Healthcare professional | `clinician@mediguard.example` | `Clinician-Demo-2026` | The same, and see the detailed analysis |
| Admin | `admin@mediguard.example` | `Admin-Demo-2026` | Answer reports, change records and roles, see all checks |

Everyone can check packages, keep a history, download it as CSV or PDF, and report a result.

These passwords are public. The demo accounts are created only when `APP_ENV` is not `production` and
`SEED_DEMO_DATA` is `true`. Registering always creates a consumer account.

The sample medicines and batches are invented and labelled `SAMPLE`. Never use them to judge a real medicine. An
admin can add real records on the **Medicines** page.

## How it decides

| Answer | When |
|---|---|
| Suspicious | The batch number or a date on the package differs from the record |
| Appears genuine | Name, batch number and expiry date match the record, and nothing else speaks against it |
| Unable to verify | Everything else: a bad photo, unreadable print, or no record |

An unreadable photo or a missing record never makes a package suspicious. [How it is built](docs/ARCHITECTURE.md) has
the diagrams.

## What it cannot do

- **It cannot see what is inside a package.** A copy with the right name, batch number and dates passes.
- **It has never been tested on counterfeit medicines**, and no accuracy is claimed for them.
- **None of its own models has been trained yet.** It works without them, and every result says so. The package is
  found by a general model or by its print, and the look of the package is not judged.
- **Even when trained, the visual model will probably not work on brands it has not seen.** The public photo sets are
  small, cover few brands, and nobody confirmed their labels in a laboratory.
- **Its records are samples.** With real records it is only as good as they are.

Measured results, with the commands that produced them, are in [docs/EVALUATION.md](docs/EVALUATION.md).

## Settings

Every setting is listed with its default in [.env.example](.env.example). Change it in `.env`, then run
`docker compose up -d`. The ones you are most likely to need:

| Setting | Default | What it does |
|---|---|---|
| `FRONTEND_PORT`, `BACKEND_PORT`, `MYSQL_PORT` | 5173, 8010, 3307 | Change them if a port is in use. Change `FRONTEND_ORIGIN` along with the first |
| `BIND_ADDRESS` | `127.0.0.1` | `0.0.0.0` opens the site to other devices on your network |
| `APP_ENV` | `development` | `production` leaves out the demo accounts |
| `RETENTION_DAYS` | 90 | When photos and the text read from them are deleted. 0 keeps them |
| `MAX_WRONG_PASSWORDS`, `MAX_CHECKS_PER_10_MINUTES` | 10, 30 | Limits against misuse |
| `CNN_ARCH` | `efficientnet_b0` | Which visual model is used: this one or `resnet50` |
| `ROBOFLOW_API_KEY` | empty | Needed only to download training photos |

How the photo limits were chosen: [docs/QUALITY_THRESHOLDS.md](docs/QUALITY_THRESHOLDS.md).

**Before anyone else uses it**, read the known limits in [docs/SECURITY.md](docs/SECURITY.md). The most important one
is that it has no HTTPS of its own.

## Train the models

1. Create a free key at [roboflow.com](https://roboflow.com) (Settings, API Keys) and put it in `.env` as
   `ROBOFLOW_API_KEY`.
2. With an NVIDIA graphics card:

   ```powershell
   npm run datasets -- download
   npm run datasets -- prepare
   npm run datasets -- synthesize
   npm run train -- yolo --install
   npm run train -- cnn --leave-one-source-out --install
   docker compose restart backend
   ```

   `npm run setup` installs PyTorch for the processor only. Install
   [the build for your card](https://pytorch.org/get-started/locally/) in `~/.mediguard/venv` first.

   Without a card, follow [backend/training/colab.ipynb](backend/training/colab.ipynb) in Google Colab. It ends with
   the command that brings the models back.
3. Copy the results files (`runs/*/*.json`) to `docs/results`, then run `npm run evaluate -- report` to add them to the
   evaluation page. The notebook does the copying for you.

[DATASETS.md](datasets/DATASETS.md) lists every source and its license. The
[model card](backend/model_weights/MODEL_CARD.md) says what each model is for.

## Test and measure

```powershell
npm test
```

```powershell
npm run test:mysql
```

```powershell
npm run lint
```

`npm test` needs neither Docker nor a graphics card. `npm run test:mysql` checks the tables and account rights on real
MySQL, so start the app first. It works in temporary databases and leaves your data alone. With `make` installed,
`make test`, `make dev` and the rest do the same.

```powershell
npm run accept
```

`npm run accept` starts a second, empty copy of everything, goes through the acceptance checklist against it, and
removes it again. The last outcome is in [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md).

`npm run evaluate -- --help` lists the measurements.

## Change the code

```powershell
npm run dev:backend
```

```powershell
npm run dev:frontend
```

Run them in two terminals, after `docker compose up -d mysql migrate`. The second one prints its address. Uploads then
go to `backend/storage/uploads`. If this folder is synced by OneDrive or similar, set `STORAGE_DIR` in `.env` to a
folder outside it, so that private photos are not copied to the cloud.

| Folder | What is in it |
|---|---|
| `backend/app` | The API: accounts, routes, the steps of a check, the database |
| `backend/training` | Training scripts and the Colab notebook |
| `database` | Table definitions and sample data |
| `datasets` | Downloading and preparing the training photos |
| `docs` | [Architecture](docs/ARCHITECTURE.md), [API guide](docs/API.md), [evaluation](docs/EVALUATION.md), [security](docs/SECURITY.md) |
| `frontend` | The website |
| `tests` | Automated tests |

[DECISIONS.md](DECISIONS.md) explains why things are the way they are, and [PROGRESS.md](PROGRESS.md) shows where the
project stands.

## Credits and licenses

- **Training photos** would come from public Roboflow Universe projects. Three are listed as
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), which asks you to name their authors when you publish a
  model or a result: [medicine-package](https://universe.roboflow.com/ocean-phktt/medicine-package) by ocean-phktt,
  [boxes-medicine](https://universe.roboflow.com/marianaramirezsanchez/boxes-medicine-0vnny) by marianaramirezsanchez,
  and [counterfeit_cnn](https://universe.roboflow.com/counterfeit-paracetamol/counterfeit_cnn) by
  counterfeit-paracetamol. The others state no license that could be confirmed, so check each one before publishing
  anything trained on it. No photo is part of this repository.
- **Product photos for measuring name reading** come from
  [Italian-OTC-medicines](https://huggingface.co/datasets/mennox/Italian-OTC-medicines) on Hugging Face, Apache 2.0.
- **YOLOv8** by Ultralytics is under **AGPL-3.0**. Offering this app to others over a network means publishing its
  source code under the same license, or buying a license from Ultralytics.
- **RapidOCR** is under Apache 2.0, and the **Atkinson Hyperlegible** typeface under the SIL Open Font License.
