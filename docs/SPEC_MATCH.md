# The project and its specification

What [PLATFORM_SPEC.md](PLATFORM_SPEC.md) asks for and what is there, on 30 December 2026.

## Changed to match it

- **Folders (chapter 16).** Pages, routes, services, models, data and seed files have the places and names of the
  specification.
- **Seed files.** `database/seed_medicines.sql`, `seed_qr_data.sql`, `seed_price_data.sql` and `seed_rare_medicines.sql` hold
  the same records that the application loads itself. `python scripts/write_seeds.py` writes them, and a test
  compares them.
- **Clinical trials.** One more table, `medicine_clinical_trials`, filled from the public interface of ClinicalTrials.gov:
  153 trials for 46 of the 56 medicines, 8 of them with a site in India. All trials in India are kept, and the
  newest of the others up to five for each medicine. Only trials that were going on, and only if the medicine is one of
  their treatments.
- **Investigational.** The filter finds medicines with that status in a country, and medicines in a trial that is going
  on there. A trial never changes the approval, marketing or supply of a medicine.
- **Websites of manufacturers.** 40 of 56 medicines link to one. A link is only kept if the page answered and named the
  brand, the ingredient and the company. Most are written for the United States. None was used as proof of supply in
  India.
- **MySQL everywhere.** `START-MEDIGUARD.bat` uses MySQL too.

## Sources that were not copied

| Source | Why |
|---|---|
| ABDM Drug Registry | A web application. No public interface and no terms for copying were found |
| CTRI | Public pages, but no interface and no terms for copying were found |

Both are in the list of sources, so an admin can record single facts with a link. A bulk copy needs the permission of
the publisher.

## Still open

| Part | What is missing |
|---|---|
| Trained YOLO and CNN models | Labelled photos from Roboflow (a key in `.env`) and a computer with a graphics card, such as Colab |
| Accuracy | Nothing is stated until a model has been trained and measured |
| Supply in India | Every record says "Supply not confirmed", because no official source confirms one |
| Whole price lists | NPPA and Jan Aushadhi give no open license. 14 ceiling prices are quoted one by one |
