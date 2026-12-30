# Fifty real photos, five for every case

Photos of real packages, taken by other people. Each folder is one case, and the app must give the same answer for all five
photos in it. `npm run test:photos` reads every photo for real and checks the answer.

| Folder | What it shows | Expected answer |
| --- | --- | --- |
| [matches-record](matches-record) | Everything agrees with the record | Appears genuine |
| [wrong-expiry-date](wrong-expiry-date) | The record has another expiry date | Suspicious |
| [batch-of-another-medicine](batch-of-another-medicine) | In the records, the batch belongs to another medicine | Suspicious |
| [misspelled-name](misspelled-name) | The record spells the name differently | Suspicious |
| [expired](expired) | Agrees with the record, but is past its expiry date | Appears genuine, and the result says first that it is expired |
| [unknown-batch](unknown-batch) | The medicine is in the records, this batch is not | Unable to verify |
| [other-batch-in-qr](other-batch-in-qr) | The QR code names another batch than the print | Suspicious |
| [blurry](blurry) | Out of focus | Unable to verify |
| [no-batch-visible](no-batch-visible) | Front of the box, without batch number or date | Unable to verify, with the name of the active ingredient and what it is for |
| [not-a-medicine](not-a-medicine) | A cup, toothpaste, sweetener, face gel, a contact lens | Unable to verify |

**An answer here says nothing about the real product.** None of these packages is known to be fake. The records are test
data, copied from the photos by eye. They are in [seed_photo_tests.csv](../../database/seed_photo_tests.csv), and all of
them start with `SAMPLE`.

To show a “Suspicious” answer, **the record was changed, never the print on the package**. The reference code says so:

- `-WRONG-DATE`: the record expires one year earlier than the package says.
- `-WRONG-MEDICINE`: the batch numbers of these five boxes were swapped in the records.
- `-OTHER-SPELLING`: one letter of the name in the record was changed.

The white QR codes in `other-batch-in-qr` were added beside the boxes for this test. They say “SAMPLE QR, added for a test”.

You can also pick any of these photos on the check page of the app. With the sample data loaded, it gives the same answers.

## What is printed on the packages

Read by eye. “Made” is empty when the package does not show it.

| Photo | Package | Batch | Made | Expires | In the record |
| --- | --- | --- | --- | --- | --- |
| `matches-record/blopress-8` | Blopress 8 mg, Hikma | 240454, without a label | 08.24 | 08.27 | The same |
| `matches-record/clamycine-250` | Clamycine 250 mg, Galpharma | G253 | 06/2024 | 06/2027 | The same |
| `matches-record/hypoten-50` | Hypoten 50 mg, Hikma | 250025, without a label | 01.25 | 01.28 | The same |
| `matches-record/ibuphil-400` | Ibuphil 400 mg | ST358 | | 08/2027 | The same |
| `matches-record/levodis-500` | Levodis 500 mg, 10 tablets, Galpharma | G206 | 02/2025 | 02/2027 | The same |
| `wrong-expiry-date/aprofort-150-5` | Aprofort 150/5 mg, Teriak | 25001 | 02/25 | 02/27 | Expires 02/2026 |
| `wrong-expiry-date/capocard-50` | Capocard 50 mg | 1P0981B | Sep 2024 | Sep 2027 | Expires 09/2026 |
| `wrong-expiry-date/ibuphil-600` | Ibuphil 600 mg | st407 | | 12/2027 | Expires 12/2026 |
| `wrong-expiry-date/novaclav-500` | NovaClav 500/62.5 mg, Adwya | 25004 | 02.25 | 02.27 | Expires 02/2026 |
| `wrong-expiry-date/vitapred-5` | Vitapred 5 mg, Taha Pharma | 25036 | 02/25 | 02/27 | Expires 02/2026 |
| `batch-of-another-medicine/astair-10` | Astair 10 mg, Opalia | 026 | 05/24 | 05/26 | 026 belongs to Cincor 10 |
| `batch-of-another-medicine/cincor-10` | Cincor 10 mg | 1P1357A | Déc 2024 | Déc 2027 | 1P1357A belongs to Elixtra 2.5 |
| `batch-of-another-medicine/clamycine-500` | Clamycine 500 mg, Galpharma | G209 | 06/2024 | 06/2027 | G209 belongs to Debricol 200 |
| `batch-of-another-medicine/debricol-200` | Debricol 200 mg, Galpharma | G317 | 02/2025 | 02/2028 | G317 belongs to Clamycine 500 |
| `batch-of-another-medicine/elixtra-2-5` | Elixtra 2.5 mg, Opalia | 014 | 10/24 | 10/26 | 014 belongs to Astair 10 |
| `misspelled-name/estrado-2` | Estrado 2 mg, Lino Pharma | 4007 | 04/24 | 04/26 | Named Estrada 2 |
| `misspelled-name/levorec-500` | Levorec 500 mg, Recordati | 003 | 11/24 | 11/26 | Named Levoric 500 |
| `misspelled-name/myolax-4` | Myolax 4 mg, Adwya | 24017 | 11.24 | 11.26 | Named Myolex 4 |
| `misspelled-name/novasfon-80` | Novasfon 80 mg, Adwya | 24001 | 05.24 | 05.26 | Named Novasfan 80 |
| `misspelled-name/serotyl-20` | Serotyl 20 mg, Galpharma | G167 | 09/2024 | 09/2027 | Named Seratyl 20 |
| `expired/araven-150` | Araven 150 mg | P061 | | 01/2026 | The same |
| `expired/cetamol-250` | Cetamol 250 mg, PyongSu | 001 | 10.03.2008 | 02.2011 | The same |
| `expired/coaraven-150` | Coaraven 150/12.5 mg | P093 | | 11/2026 | The same |
| `expired/coaraven-300` | Coaraven 300/12.5 mg | P195 | | 09/2026 | The same |
| `expired/epinephrine-ampoule-box` | Epinephrine 0.1 mg/mL, Hospira | 78-127-DK | | 1MAR2011 | The same |
| `unknown-batch/afusidic-250-other-batch` | Afusidic 250 mg, 20 tablets, Opalia | 087 | 09/24 | 09/26 | Only batch 053 |
| `unknown-batch/blopress-16` | Blopress 16 mg, Hikma | 240312, without a label | 06.24 | 06.27 | No batch |
| `unknown-batch/hypoten-100` | Hypoten 100 mg, Hikma | 240390, without a label | 07.24 | 07.27 | No batch |
| `unknown-batch/levodis-500-other-batch` | Levodis 500 mg, 5 tablets, Galpharma | G205 | 02/2025 | 02/2027 | Only batch G206 |
| `unknown-batch/nexus-40` | Nexus 40 mg, Hikma | 240479B, without a label | 07.24 | 06.26 | No batch |
| `other-batch-in-qr/afusidic-250` | Afusidic 250 mg, 10 tablets, Opalia | 053 | 09/24 | 09/26 | The same |
| `other-batch-in-qr/co-aradeux-150` | Co-Aradeux 150/12.5 mg | 1P0997A | Sep 2024 | Sep 2026 | The same |
| `other-batch-in-qr/enomeral-20` | Enomeral 20 mg, Taha Pharma | 25040 | 03/23 | 02/26 | The same |
| `other-batch-in-qr/glimid-4` | Glimid 4 mg, Adwya | 24004 | 10.24 | 10.27 | The same |
| `other-batch-in-qr/levorec-750` | Levorec 750 mg, Recordati | 003 | 11/24 | 11/26 | The same |
| `blurry/araven-300` | Araven 300 mg | P157 | | 01/2027 | The same, but the photo is blurry |
| `blurry/actipp-20` | Actipp 20 mg | Not visible | | | None |
| `blurry/adol-1000` | Adol 1000, Arabic side | Not visible | | | None |
| `blurry/doliprane-vitamin-c` | Doliprane Vitamine C | Not visible | | | None |
| `blurry/mefor-850` | Mefor 850 mg | Not visible | | | None |

The photos in `no-batch-visible` (Augmentin, Celebrex, Doliprane, Panadol and Plavix) have a record of the medicine, without
a batch. The photos in `not-a-medicine` have no record.
The contact lens label is the hard one: it shows a batch number (OF0827) and dates, like a medicine.

## Limits

- 43 of the 50 photos come from two collections of Tunisian boxes, so most labels are French. Indian strips are in
  [datasets/medicine_images/real](../../datasets/medicine_images/real/README.md).
- The records were written for exactly these photos, and the reading rules were improved with them. Fifty right answers here
  are not a measure of how often the app is right with other photos.
- Five more boxes were tried and left out, because the app reads them wrongly: Cincor 5 (“Jan 2027” becomes “Jen 2027”),
  Vitapred 20 (batch 25103 becomes 255103), Domper 10 (the name falls apart), Levorec 500 with 5 tablets (11/26 becomes 1/26)
  and Blopress Plus 16/12.5 (it is taken for Blopress 16). With the right records, the answer for them is “Unable to verify”.

## Authors and licenses

All photos were made smaller. The changed photos have the same license as the originals.

| Photos | Source | Author | License |
| --- | --- | --- | --- |
| All others | [Tunisian_Medicine_Boxes](https://huggingface.co/datasets/Malek-Messaoudi/Tunisian_Medicine_Boxes), where the background was already removed. Cut to the box | Malek-Messaoudi | MIT |
| `blurry/adol-1000`, `blurry/doliprane-vitamin-c` | [Medication_Boxes_Arabe_Latin](https://huggingface.co/datasets/ApyHTML19/Medication_Boxes_Arabe_Latin) | ApyHTML19 | MIT |
| `expired/cetamol-250` | [Generic paracetamol dprk.jpg](https://commons.wikimedia.org/wiki/File:Generic_paracetamol_dprk.jpg) | Kristoferb | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0) |
| `expired/epinephrine-ampoule-box` | [Epinephrine 1-10000(1).JPG](https://commons.wikimedia.org/wiki/File:Epinephrine_1-10000(1).JPG) | Intropin | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0) |
| `not-a-medicine/contact-lens-label` | [Amanda-soft-prescription-contact-lens-blister-label.jpg](https://commons.wikimedia.org/wiki/File:Amanda-soft-prescription-contact-lens-blister-label.jpg) | Roshalens | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| `not-a-medicine/face-gel-tube` | [Clean & Clear Advantage.jpg](https://commons.wikimedia.org/wiki/File:Clean_%26_Clear_Advantage.jpg) | AleksNina | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| `not-a-medicine/paper-cup` | [HK Drink … paper cup … Jan-2011.JPG](https://commons.wikimedia.org/wiki/File:HK_Drink_%E7%82%BA%E6%82%A8%E5%81%9A%E8%B6%B3100_%E5%88%86_%E7%9A%84_Cafe_de_Coral_%E5%A4%A7%E5%AE%B6%E6%A8%82_1%E7%B4%99%E6%9D%AF_paper_cup_%E5%A5%BD%E7%AB%8B%E5%85%8B_Harlicks_Jan-2011.JPG) | Seakiam | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0) |
| `not-a-medicine/sweetener-packets` | [No-Calorie-Sweetener-Packets.jpg](https://commons.wikimedia.org/wiki/File:No-Calorie-Sweetener-Packets.jpg) | Evan-Amos | Public domain |
| `not-a-medicine/toothpaste-sachet` | [Sensodyne twin sachet.jpg](https://commons.wikimedia.org/wiki/File:Sensodyne_twin_sachet.jpg) | Supergabbyshoe | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0) |
