# MediGuard

MediGuard checks a photo of a medicine package. It reads the name, strength, manufacturer, batch number and dates,
fills them into a form that you can correct, compares them with reference records, and answers **Appears genuine**,
**Suspicious** or **Unable to verify**, with the reasons.

| Part | Account needed |
|---|---|
| **AI Medicine Verification** of a package photo | No |
| **Compare Medicine Prices** of exactly the same formulation, after a verification | No |
| **Medicine QR Scanner**, with the camera or a photo | No |
| **Medicine Information Search**: ingredients, uses, precautions, interactions, each with its source | No |
| **Rare Disease-Related Medicines**: approval and supply, India and other regions apart | No |
| **Expert review** of a suspicious package by a healthcare professional | Yes, a free one |

> **Preliminary screening only.** MediGuard cannot confirm that a medicine is genuine or counterfeit.
> Ask a pharmacist, the manufacturer or your medicines regulator, and do not change your medication
> because of a result.

## Run it

There are two ways. Both store their data on your computer only.

### On Windows, with one file

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) for MySQL. `setup.bat` does not install it.

On a new laptop, extract the ZIP and double-click **`setup.bat`**. If a blue "Windows protected your PC" box opens, choose
**More info**, then **Run anyway**. It installs Node.js, Python and the Microsoft Visual C++ runtime if they are missing, and
then starts MediGuard. After that, double-click **`START-MEDIGUARD.bat`**.

Start Docker Desktop first. The file installs what is missing, starts MySQL, creates the tables with the sample data,
starts the API and the website, and opens http://localhost:5173, or the next free port. Closing its window stops the
API and the website. MySQL stays on until `docker compose stop mysql`. The records are the ones that `npm run dev`
shows too. Photos go to `%USERPROFILE%\.mediguard\local\photos`.

**MySQL without Docker.** Install MySQL 8.4 yourself, create the two databases and two accounts of
[01-databases-and-users.sh](database/docker-init/01-databases-and-users.sh) with the passwords from `.env`, and write
its port to `MYSQL_PORT` in `.env`. What answers on that port is used. To look at the app without any MySQL, set
`MEDIGUARD_SQLITE=1`: it then keeps everything in one SQLite file.

### With Docker

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/), [Node](https://nodejs.org) 22.12 or
newer, [Python](https://www.python.org/downloads/) 3.11 or 3.12, and about 10 GB of free disk space.

```powershell
npm run setup
npm run dev
```

`npm run setup` creates `.env` with random secrets and installs everything. It downloads a few GB the first time.
`npm run dev` starts MySQL, the API and the website, creates the tables and loads the sample data. Docker cannot build from a
folder that OneDrive syncs ("invalid file request"). Then move the project out of it, or use `START-MEDIGUARD.bat`.

| Address | What it is |
|---|---|
| http://localhost:5173 | The website |
| http://localhost:8010/docs | The API, where you can try every route |
| `127.0.0.1:3307` | MySQL |

`docker compose down` stops everything and keeps the data. `docker compose down -v` also deletes the database and
every uploaded photo.

## Try it

1. Open **AI Verification** and pick a sample: eight made-up packages or eight photos of real ones. They are also in
   [sample photos](datasets/medicine_images/README.md) and [datasets/medicine_images/real](datasets/medicine_images/real/README.md), with the answer that each one should get.
2. The app reads the photo and fills in the form. Correct anything that is wrong, then choose **Start Verification**.
3. **Compare Medicine Prices** lists products with the same ingredients, strength, form, route and release type.
4. After a suspicious result, such as the sample "Wrong expiry date", choose **Request Expert Review**. The request
   goes on by itself once you have an account. Sign in as the admin to assign it, as the professional to answer it, and
   as yourself to read the answer.
5. **QR Scanner** has five sample codes, and **Medicine Search** suggests names while you type.

Fifty more real photos, five for every kind of answer, are in [tests/real_photos](tests/real_photos/README.md).

Without an account you can open the result in the same browser tab for a day. An account keeps all your checks in one
list, which you can download as CSV or PDF.

Staff need an account. The sign-in page has a button for each of these:

| Role | Email | Password | Can also |
|---|---|---|---|
| Consumer | `consumer@mediguard.example` | `Consumer-Demo-2026` | |
| Healthcare professional | `clinician@mediguard.example` | `Clinician-Demo-2026` | Review the packages that an admin assigns, report codes that do not match |
| Second healthcare professional | `reviewer@mediguard.example` | `Reviewer-Demo-2026` | The same. With two of them an admin can also reassign a request |
| Admin | `admin@mediguard.example` | `Admin-Demo-2026` | Assign expert reviews, change all records, import files, manage accounts, see analytics and the activity log |

These passwords are public. The demo accounts are created and shown only when `APP_ENV` is not `production` and
`SEED_DEMO_DATA` is `true`. Healthcare professionals can register too, but get requests only after an admin has approved them.
Admin accounts are added by an admin.

**What is real and what is not.** The batches, the medicines of `SAMPLE …` companies, their prices and the codes for the
scanner are invented, except some batch records that were copied from the photos of real packages to test them. Never use them to
judge a real medicine. The medicine information, the rare disease list and the other prices are a small selection from official
sources, copied on 29 December 2026. Every entry names its source and date. An admin can change all of it under
**Administration**, or import CSV and Excel files there.

## How it decides

| Answer | When |
|---|---|
| Suspicious | Clear print differs from the record, such as another date, a batch of another medicine or a misspelled brand, the QR code names another batch than the print, or the package expires before it was made |
| Appears genuine | Name, batch number and expiry date match the record, the photo is clear, and nothing else speaks against it |
| Unable to verify | Everything else: a bad photo, unreadable print or no record |

Below the answer stands **what was found**, such as “No batch number was found on this side” or “The medicine is in the records, but
this batch is not”, and what to do next. The active ingredients read on the package are named with what they are used for, also
when there is no record. If the batch number is on another side of the box, a second photo fills it in.

An unreadable photo or a missing record never makes a package suspicious. A package that matches its record but is
past its expiry date still appears genuine, and the result says first that it has expired. The **evidence** number
says how much could be read and compared. It is not the chance that a medicine is genuine.

[How it is built](docs/ARCHITECTURE.md) has the diagrams.

## Second opinion from Gemini (optional, off)

With a [Gemini key](https://aistudio.google.com/apikey) in `.env`, Google's Gemini also looks at each photo, fills in
print that the app missed, and looks up what is publicly known about the medicine's name:

```
GEMINI_API_KEY=your key
KEEP_OFFLINE=false
```

`KEEP_OFFLINE` matters only for Docker, where the API otherwise has no internet access. Without Docker, the key can
also be in a file named `config.txt` next to `.env`.

**Every photo is then sent to Google**, and the upload page says so. Names, accounts and addresses are never sent.
Gemini can make a result stricter, but it can never make a package appear genuine by itself. This part was tested with
recorded answers only, because there was no key to try it with.

## What it cannot do

- **It cannot see what is inside a package.** A copy with the right name, batch number and dates passes.
- **It has never been tested on counterfeit medicines**, and no accuracy is claimed for them.
- **It does not judge the look of a package.** A visual model was trained for that, but it was not reliable on photos from
  sources it had never seen, so it is left out. The public photo sets are small, cover few brands, and nobody confirmed
  their labels in a laboratory.
- **Its package detector can miss a package**, above all the front of a large box that fills the photo. The app then asks
  for another photo. The detector was tested only on photos from the same three sources as its training.
- **Its batch records and QR codes are samples.** No Indian authority publishes a list of genuine batches or codes that an
  application may use, so a real package mostly gets "Unable to verify" and a real code "Unregistered code".
- **It has no live data.** It does not know today's price or whether a pharmacy has a medicine in stock, and says so.
- **The medicine list is a selection**, not a full catalogue. A missing name says nothing about a medicine.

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
| `MAX_WRONG_PASSWORDS`, `MAX_CHECKS_PER_10_MINUTES`, `MAX_ANONYMOUS_CHECKS_PER_10_MINUTES` | 10, 30, 15 | Limits against misuse |
| `MAX_SEARCHES_PER_MINUTE`, `MAX_SCANS_PER_10_MINUTES` | 120, 60 | The same for the medicine search and the QR scanner, per address |
| `OUTDATED_AFTER_DAYS` | 180 | After this, the admin is reminded to compare a record with its source again |
| `CHECK_PASS_HOURS` | 24 | How long a visitor without an account can open their own result |
| `GEMINI_API_KEY`, `KEEP_OFFLINE` | empty, `true` | The optional second opinion, see above |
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
   npm run train -- cnn --leave-one-source-out
   docker compose restart backend
   ```

   `--install` puts a model into the app. Add it for the visual model only if it also works on the sources that were
   left out (`unseen_source` in its results file).

   `npm run setup` installs PyTorch for the processor only. Install
   [the build for your card](https://pytorch.org/get-started/locally/) in `~/.mediguard/venv` first.

   Without a card, follow [backend/training/colab.ipynb](backend/training/colab.ipynb) in Google Colab. It ends with
   the command that brings the models back.
3. Copy the results files (`runs/*/*.json`) to `docs/results`, then run `npm run evaluate -- report` to add them to the
   evaluation page. The notebook does the copying for you.

[DATASETS.md](datasets/DATASETS.md) lists every source and its license. The
[model card](model_weights/MODEL_CARD.md) says what each model is for.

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
removes it again. It writes the outcome to `docs/ACCEPTANCE.md`.

`npm run check:samples` runs the sample photos through the app and compares the answers with
[datasets/medicine_images/README.md](datasets/medicine_images/README.md). `npm run evaluate -- --help` lists the measurements.

```powershell
npm run test:photos
```

`npm run test:photos` reads the fifty photos in [tests/real_photos](tests/real_photos/README.md) and checks the answer for each
one. It takes several minutes, so `npm test` leaves it out.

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
| `database` | `schema.sql`, the same records as SQL in `seed_*.sql`, the invented data in `demo` |
| `datasets` | Downloading and preparing the training photos, sample QR codes, and the official data in `medicine_reference`, `medicine_prices` and `rare_medicines` |
| `docs` | [Architecture](docs/ARCHITECTURE.md), [API guide](docs/API.md), [evaluation](docs/EVALUATION.md), [security](docs/SECURITY.md) |
| `frontend` | The website |
| `datasets/medicine_images` | Photos to try the app with: made-up packages, and real ones in `datasets/medicine_images/real` with their authors and licenses |
| `model_weights` | The trained package detector, and the [model card](model_weights/MODEL_CARD.md) |
| `scripts` | Setup, the one-click start, sample photos, measurements and the acceptance run |
| `tests` | Automated tests, and fifty real photos in `tests/real_photos` with their authors and licenses |

[docs/SPEC_MATCH.md](docs/SPEC_MATCH.md) compares the project with its specification.
[DECISIONS.md](docs/DECISIONS.md) explains why things are the way they are, and [PROGRESS.md](docs/PROGRESS.md) shows where the
project stands.

## Credits and licenses

- **Clinical trials** are a selection from [ClinicalTrials.gov](https://clinicaltrials.gov/), US National Library of Medicine,
  copied on 30 December 2026. Statuses change after that day.
- **Medicine information** is shortened from US drug labels in [openFDA](https://open.fda.gov/license/) (CC0 1.0). **Rare disease
  medicines** come from the medicine data tables of the [European Medicines Agency](https://www.ema.europa.eu/en/about-us/about-website/legal-notice),
  which is the source of these data, and from the US FDA. The disease names and ORPHA codes are from
  [Orphadata](https://www.orphadata.com/) by Inserm (CC BY 4.0).
- **Single prices and approvals in India** are quoted with source and date from the NPPA, the Jan Aushadhi list and the CDSCO. These
  lists have no open license. Ask the publisher before you import a whole one. Details are in
  [DATASETS.md](datasets/DATASETS.md#medicine-data).
- **The package detector** in `model_weights` was trained with photos of three public Roboflow Universe projects under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/):
  [medicine-package](https://universe.roboflow.com/ocean-phktt/medicine-package) by ocean-phktt,
  [boxes-medicine](https://universe.roboflow.com/marianaramirezsanchez/boxes-medicine-0vnny) by marianaramirezsanchez,
  and [medicineboxes](https://universe.roboflow.com/fernando-vela-rdnuo/medicineboxes) by fernando-vela-rdnuo.
  All classes were merged into one, and copies were removed. [DATASETS.md](datasets/DATASETS.md) lists the sources of the
  models that are left out. No training photo is part of this repository.
- **Product photos for measuring name reading** come from
  [Italian-OTC-medicines](https://huggingface.co/datasets/mennox/Italian-OTC-medicines) on Hugging Face, Apache 2.0.
- **YOLOv8** by Ultralytics is under **AGPL-3.0**. Offering this app to others over a network means publishing its
  source code under the same license, or buying a license from Ultralytics.
- **RapidOCR** is under Apache 2.0, and the **Atkinson Hyperlegible** and **Gabarito** typefaces under the SIL
  Open Font License. The medicine boxes on the website were drawn for this project in CSS.
