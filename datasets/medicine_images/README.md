# Sample photos

Photos of made-up packages, drawn by [scripts/make_samples.py](../../scripts/make_samples.py). They match the sample records in
[database/demo/sample_medicines.sql](../../database/demo/sample_medicines.sql). Nothing here is a real medicine, and every box says so.

| Photo | What it shows | Expected answer |
| --- | --- | --- |
| `matches-records.jpg` | Everything on the box is the same as in the records | Appears genuine |
| `wrong-expiry-date.jpg` | The expiry date is two years later than recorded | Suspicious |
| `wrong-batch.jpg` | The batch number belongs to another medicine | Suspicious |
| `misspelled-brand.jpg` | One letter of the name is wrong: Samplumol for Samplomol | Suspicious |
| `expired.jpg` | The same as in the records, but past its expiry date | Appears genuine |
| `unknown-batch.jpg` | The records do not know this batch | Unable to verify |
| `other-batch-in-qr.jpg` | The QR code names another batch than the print | Suspicious |
| `blurry.jpg` | Out of focus, so the print is lost | Unable to verify |

The expired box still “appears genuine”, because the question is whether the package agrees with its record. The result says
first that it is past its expiry date and tells you to ask a pharmacist.

Photos of real packages are in [real](real/README.md). Fifty more, five for every case, are in
[tests/real_photos](../../tests/real_photos/README.md).

`npm run check:samples` runs all of them through the app and compares the answers with this table.
