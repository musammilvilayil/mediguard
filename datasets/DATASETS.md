# Datasets

What the project uses for training and measuring, where it comes from, and what state it is in.

**No model has been trained yet.** The Roboflow sources need a free API key, which is not set.

## Getting them

```powershell
npm run datasets -- download
npm run datasets -- prepare
npm run datasets -- stats --write
```

`download` reads `ROBOFLOW_API_KEY` from `.env`. Without it, the Roboflow sources are skipped and their
addresses are printed. A set downloaded by hand is added with:

```powershell
npm run datasets -- download --from-zip counterfeit-cnn C:\path\to\download.zip
```

Files are kept in `~/.mediguard/datasets`, outside this folder. Set `MEDIGUARD_DATA` to use another place.

## What there is now

Made by `npm run datasets -- stats --write`. "(plan)" marks a number or license taken from the project plan
and not yet checked against the files.

<!-- stats:start -->
### Sources

| Source | Used for | License | Images | Classes | Downloaded |
| --- | --- | --- | --- | --- | --- |
| [ocean-medicine-package](https://universe.roboflow.com/ocean-phktt/medicine-package) | Finding the package | CC BY 4.0 (plan) | 3,446 (plan) |  | not downloaded |
| [boxes-medicine](https://universe.roboflow.com/marianaramirezsanchez/boxes-medicine-0vnny) | Finding the package | CC BY 4.0 (plan) | 12,598 (plan) |  | not downloaded |
| [yaohe-medicine-box](https://universe.roboflow.com/yaohe/medicine-box-jdjcw) | Finding the package | not stated | 648 (plan) |  | not downloaded |
| [vela-medicineboxes](https://universe.roboflow.com/fernando-vela-rdnuo/medicineboxes) | Finding the package | not stated | unknown |  | not downloaded |
| [one4all-medicinebox](https://universe.roboflow.com/one4all/medicineboxdetection-4yibx) | Finding the package | not stated | unknown |  | not downloaded |
| [amrita-name-expiry](https://universe.roboflow.com/amrita-vishwa-vidyapeetham-wtgwo/name-expiry-detection) | Finding the name, batch number and dates | not stated | unknown |  | not downloaded |
| [tablets-name-date](https://blog.roboflow.com/ocr-lot-code-and-expiry-date-verification/) | Finding the name, batch number and dates | not stated | 1,716 (plan) |  | not downloaded |
| [counterfeit-cnn](https://universe.roboflow.com/counterfeit-paracetamol/counterfeit_cnn) | Comparing the look | CC BY 4.0 (plan) | unknown |  | not downloaded |
| [kpf72-authenticity](https://universe.roboflow.com/deep-learning-kpf72/medicine-authenticity-classification-foqrv) | Comparing the look | not stated | unknown |  | not downloaded |
| [harshini-counterfeit](https://universe.roboflow.com/harshini-t-g-r/counterfeit_med_detection) | Comparing the look | not stated | unknown |  | not downloaded |
| [fakemeddetection](https://universe.roboflow.com/fakemeddetection/fakemeddetection) | Comparing the look | not stated | unknown |  | not downloaded |
| [drkehowler-prototype](https://universe.roboflow.com/drkehowler-yahoo-com/prototype-development-c88lum) | Comparing the look | not stated | unknown |  | not downloaded |
| [italian-otc](https://huggingface.co/datasets/mennox/Italian-OTC-medicines) | Measuring text reading | apache-2.0 | 718 |  | 2026-12-20 |

### Prepared sets

**Finding the package:** not prepared.

**Finding the name, batch number and dates:** not prepared.

**Comparing the look:** not prepared.
<!-- stats:end -->

## Medicine data

The search, the price comparison and the rare disease section use a small selection from official sources, copied on 2026-12-29. The
files are in [medicine_reference](medicine_reference), [medicine_prices](medicine_prices) and
[rare_medicines](rare_medicines), and every row names its source, address and date.

| File | Rows | Source | Reuse |
|---|---|---|---|
| `medicine_information.csv` | 74 | openFDA drug labels, shortened | CC0 1.0 |
| `rare_medicines.csv`, `rare_country_status.csv` | 56, 168 | EMA medicine data tables, Drugs@FDA, FDA orphan designations, CDSCO lists of new drugs | EMA with acknowledgement, FDA CC0 1.0, CDSCO single facts only |
| Disease names and ORPHA codes in it | | Orphadata, Inserm | CC BY 4.0 |
| `rare_availability.csv` | 56 | National portal for rare diseases | Link only. No source confirms supply or stock, so every row says so |
| `indian_products.csv` | 138 | Jan Aushadhi product list, NPPA Pharma Sahi Daam | Single prices with source and date |
| `ceiling_prices.csv` | 14 | NPPA | Single prices with source and month |

- **Whole lists of the NPPA, PMBI and CDSCO are not included**, because they have no open license. After asking the publisher, an admin
  can import one under **Administration → Import a file**.
- **"Status unknown" means that the named list does not mention the medicine.** It does not mean "not approved".
- **Not used yet:** the ABDM Drug Registry, ClinicalTrials.gov, CTRI and the websites of manufacturers. So no medicine has the status
  "Investigational" or "Supply confirmed" so far. An admin can record them.
- **The files are made by** `datasets/build_medicine_information.py`, `build_rare_medicines.py` and `build_indian_prices.py` from
  downloads that are not part of the project. `datasets/build_qr_samples.py` draws the invented codes in `datasets/qr_samples`.

## How the sets are made

- **One class per purpose.** Every kind of package becomes `package`. Print becomes `name`, `batch` or `date`.
  Looks become `authentic` or `counterfeit`, and unlabeled photos are dropped.
- **Bad boxes are dropped:** outside the photo, smaller than 1% of a side, or not readable.
- **Repeated photos are dropped.** Photos are compared with a 64-bit perceptual hash. A distance of 3 or less
  counts as the same photo.
- **Splits are 70/15/15 by group, not by photo.** A group is one capture session (frames of one video, or phone
  photos of one day) plus everything that looks nearly the same (distance 8 or less). Without this, the test set
  would hold near copies of training photos and the results would look better than they are.
- `manifest.csv` in each set names the source and original file of every photo, and `summary.json` says what was
  dropped and why.

## Synthetic counterfeits

`npm run datasets -- synthesize` edits authentic training photos: colour shift, coarse reprint, misplaced print,
bent artwork, smeared ink. `synthetic.csv` logs each change and its random seed.

They are used **for training only, never for validation or testing**, and results are reported with and without
them. A model that recognises these edits has not shown that it recognises real counterfeits.

## Limits

- The authenticity sets are small, cover few brands, and nobody has confirmed their labels in a laboratory.
- They were mostly photographed by one team each. A model can learn the table or the camera instead of the
  medicine. Training with one source left out shows how much that matters.
- The Italian set has product pictures from a shop, not phone photos, so reading them is easier than real use.
  Five of its 718 files are web pages saved as `.jpg`. The other 713 are used.

## Credits

Sources under CC BY 4.0 must be credited wherever the trained models are published: *medicine-package* by
ocean-phktt, *boxes-medicine* by marianaramirezsanchez, and *counterfeit_cnn* by counterfeit-paracetamol, all on
Roboflow Universe. *Italian-OTC-medicines* by mennox on Hugging Face is under Apache-2.0.
